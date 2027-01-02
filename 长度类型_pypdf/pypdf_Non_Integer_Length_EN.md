# pypdf's `/Length` is not an integer: a TypeError from the comparison and another from `read()`

A PDF stream gives its byte count in `/Length`, which the spec requires to be an integer. In a broken file it can be a dictionary, a name, a boolean, a string, an array, a float, or even `null`. On main (`4b6ca7cb`) these do not fall back to the `endstream` scan as a damaged length; they throw a `TypeError`, on two different lines. [#4653](https://github.com/py-pdf/pypdf/pull/4653) by phanindrasai27 (title `ROB: Fall back to the endstream scan when /Length is not a number`, Fixes [#4652](https://github.com/py-pdf/pypdf/issues/4652), an issue the author opened himself on 12-15) treats a non-integer `/Length` just like a missing length: non-strict warns `/Length is not an integer @pos=…` and reads to `endstream`, strict raises `PdfStreamError("Stream length is not an integer")`. The head under review was `53a5d952`; the PR merged into main on 2026-12-31 (merge commit `4fcd75e0`, final head `2417da17`).

## Two TypeErrors, two paths

`_read_stream_data()` lives in `pypdf/generic/_data_structures.py`. On base, after taking `/Length`, dereferencing an `IndirectObject` and handling `None`, it is used like this:

```python
if length is None:  # if the PDF is damaged
    length = -1
pstart = stream.tell()
...
if length >= 0:
    if length > configuration.maximum_declared_stream_length:
        raise LimitReachedError(...)
    data["__streamdata__"] = stream.read(length)
```

The non-numeric shapes (`DictionaryObject`, `NameObject`, `BooleanObject`, `TextStringObject`, `ArrayObject`) land on `length >= 0` and raise `TypeError: '>=' not supported between instances of 'DictionaryObject' and 'int'` (the type name follows the shape). PDF `null` does the same: the code's `length is None` catches Python `None`, while `/Length null` resolves to a `NullObject`, which reaches the comparison line all the same.

`_read_stream_data` already had four layers for the length: when the dictionary has no `/Length`, strict raises `Stream length not defined` and non-strict warns and fills in `NumberObject(-1)`; when the value is an indirect reference, `pdf.get_object()` resolves it once, and a `None` result (dangling reference) still lands in `length is None`; only after that comes `length >= 0`. The new type check sits between the dereference and `length >= 0`, filling the cell "there is a value, and it is not an integer"; the missing-key and `None` paths were already there.

Floats do not take this path: `FloatObject` subclasses `float`, so `19.0 >= 0` holds, the code reaches `stream.read(19.0)`, and the `TypeError: argument should be integer or None, not 'FloatObject'` is raised there. So the same "not an integer" reports separately on the comparison line and on the `read()` line. Measured over a matrix of shapes (base `4b6ca7cb`, probe `probe_4653_length.py`):

| `/Length` | main `4b6ca7cb` | head `53a5d952` |
| --- | --- | --- |
| `<< /NotANumber true >>` | `TypeError: '>=' ... 'DictionaryObject' ...` | `ContentStream`, 3 operations |
| `/NotANumber` | `TypeError: '>=' ... 'NameObject' ...` | `ContentStream`, 3 operations |
| `true` | `TypeError: '>=' ... 'BooleanObject' ...` | `ContentStream`, 3 operations |
| `(12)` | `TypeError: '>=' ... 'TextStringObject' ...` | `ContentStream`, 3 operations |
| `[1 2 3]` | `TypeError: '>=' ... 'ArrayObject' ...` | `ContentStream`, 3 operations |
| `null` | `TypeError: '>=' ... 'NullObject' ...` | `ContentStream`, 3 operations |
| `19.0` / `19.5` | `TypeError: argument should be integer or None, not 'FloatObject'` | `ContentStream`, 3 operations |

Every head row also logs one `/Length is not an integer @pos=…` warning; the table lists only the result. `19.0` and `19.5` come from `probe_4653_float.py`; `-3` and `0` work on both base and head.

The 12-16 review (base was `2a69aa1e` then, head `43fd06d5` plus tests `48126d9f`) took in all of it with a 17-shape matrix (`probe_4653_matrix.py`): an indirect `/Length` pointing at `19` reads exactly 19 bytes on both trees, no warning; an indirect `/Length` pointing at a dangling object falls back silently on both trees (resolves to `None`, taking the old `length is None` branch); the other indirect floats, indirect dictionaries and indirect `null`s still throw `TypeError` on base and fall back with one warning each on head. Positive integer `19` and negative integer `-1` read byte for byte the same on both trees. The PR's new tests were 3 red on base and 3 green on head; the full offline `pytest tests -m "not samples and not enable_socket"` at the time was base 2,659 passed / 1 failed and head 2,662 passed / 1 failed, the same failure `tests/generic/test_appearance_stream.py::test_scale_text` was red on base too — a pre-existing environment issue on that machine, unrelated to the PR. `ruff` and `mypy` were clean on both trees.

## A precondition check has to be verified against the next line

The first revision of the PR wrote the condition as `isinstance(length, (int, float))`. An inline comment at 04:53Z on 12-16 (`discussion_r4940971243`) pointed out that this still lets a `FloatObject` through, and the next line, `stream.read(length)`, still throws `TypeError`; the spec wants an integer here, and only `isinstance(length, int)` sends `/Length 19.0` and `19.5` into the `endstream` scan. The author changed it at 06:42Z, confirming that `FloatObject`'s MRO is `FloatObject, float, PdfObject` and that `NumberObject` subclasses `int`, so integer lengths take the old path as before; the warning text changed from "not a number" to "not an integer". A second inline comment at 08:16Z asked him to parametrize the regression test over `19.0` and `19.5`, which commit `48126d9f` did.

The PR description also still carried the sentence "Nothing changes for a numeric `/Length`, including a `NumberObject`, a `FloatObject`, or an `IndirectObject` that resolves to one.", which contradicts the new `isinstance(length, int)` — FloatObject now takes the fallback. A conversation comment at 12:02Z on 12-16 (`issuecomment-7769941699`) asked him to sync it, and at 12:09Z the description became "integers as before, floats (including `19.0`) take the fallback with the same warning". The type check in the code finally reads:

```python
if length is None:
    length = -1
elif not isinstance(length, int):
    if pdf is not None and pdf.strict:
        raise PdfStreamError("Stream length is not an integer")
    logger_warning("/Length is not an integer @pos=%(position)d", source=__name__, position=stream.tell())
    length = -1
```

The following `length >= 0` is false for the fallback value `-1`, so it goes through `read_until_regex(b"endstream")`.

## Strict mode and the fixture

On 12-21 the maintainer stefan6419846 raised two points: whether strict mode also warns, and whether the test could use an existing fixture instead of hand-assembling a 30-line PDF. The author answered in `e05860db` and `0f04c096`: a non-integer `/Length` in strict mode takes the same path as a missing one and raises `PdfStreamError("Stream length is not an integer")` (a missing length was already `PdfStreamError("Stream length not defined")`), and only non-strict warns and falls back. The test now reads `resources/toy.pdf` (which declares `/Length 396`), replaces that token with `<< /NotANumber true >>`, `19.0` and `19.5`, and adds a strict case. On 12-22 the author reported `pytest tests/test_generic.py` 222 passed; the 6 failures in `tests/test_reader.py` were all `FileNotFoundError` from a missing `sample-files` checkout, unrelated to this change.

What went red on Windows CI on 12-24 was this strict test: `PdfReadError: Broken xref table`, before even reaching the stream. The reason: `toy.pdf` is pure ASCII, and the Windows checkout's `core.autocrlf` turns it into CRLF, adding a byte per line, so its built-in xref offsets are all wrong; the strict reader stops when it verifies the xref. `6ea1f8d7` normalizes the fixture's `\r\n` back to `\n` in the test helper before replacing; the author reproduced the same red locally by converting the fixture to CRLF. The repo has no `.gitattributes`; he left that class of problem for a separate change.

At head `53a5d952` (12-24 merge main), measured in strict mode: with `strict=False`, a dictionary, `19.0`, `19.5` and `null` all fall back to a normal `ContentStream`; with `strict=True` they raise `PdfStreamError: Stream length is not an integer`, a missing `/Length` is still `Stream length not defined`, and the integers `-3` and `0` work on both.

`tests/test_generic.py` ends up with `_create_toy_pdf_with_length` plus three parametrized cases (ids `dict`, `float-integer-value`, `float-fractional-value`) and one strict case (`match="^Stream length is not an integer$"`); the non-strict assertions are `len(reader.pages) == 1`, `reader.pages[0].get_contents()` being a `ContentStream`, and `/Length is not an integer` in `caplog`. The original 30-line synthetic PDF builder is gone.

## Scope and status

The merged diff touches two files: `pypdf/generic/_data_structures.py` +14 lines (the type branch and a comment), `tests/test_generic.py` +39 lines, no deletions. It only changes the type check in `_read_stream_data`, and integer `/Length` behaves as before; dictionaries, names, booleans, strings, arrays, `null`, floats and indirect references resolving to floats all land on the single `not isinstance(length, int)` branch and take the same fallback. The fallback is not unbounded: `read_until_regex(b"endstream")` also uses `maximum_declared_stream_length` as its ceiling; integers above that ceiling still raise the old `LimitReachedError`, not relaxed.

The last code change during review was the 12-24 Windows fixture fix; `2417da17` on 12-31 tidied the tests per the contributing guide: the helper renamed to `_create_toy_pdf_with_length`, the non-strict case given a caplog assertion. Then stefan6419846 approved, and at 09:48Z it merged into main as `4fcd75e0`; #4652 closed at the same time.

As of 2027-01-02, the latest release 7.4.2 (2026-12-19) still has `_read_stream_data` compare `if length >= 0:` directly; the fix has not shipped in a release.

**Same "the length is broken", but look at which line breaks: the comparison line wants something comparable, the `read()` line wants an integer — a check that only blocks half of it leaves the next line to report the error.**

## How to reproduce

Five probes in the article folder; each inserts its own tree root at `sys.path[0]` and prints `pypdf.__file__`, so check that path line before trusting the output. Point `$base` and `$head` at the two checkouts and run each probe once per tree:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$base = '<pypdf checkout at 4b6ca7cb>'
$head = '<pypdf checkout at 53a5d952>'
python -B <article-folder>\probe_4653_length.py $base
python -B <article-folder>\probe_4653_length.py $head
python -B <article-folder>\probe_4653_float.py $base
python -B <article-folder>\probe_4653_float.py $head
python -B <article-folder>\probe_4653_strict.py $base
python -B <article-folder>\probe_4653_strict.py $head
python -B <article-folder>\probe_4653_strict_float.py $base
python -B <article-folder>\probe_4653_strict_float.py $head
python -B <article-folder>\probe_4653_matrix.py $base
python -B <article-folder>\probe_4653_matrix.py $head
```

`probe_4653_length.py` covers the six shapes dictionary, name, boolean, string, array, `null`; `probe_4653_float.py` covers `19.0`, `19.5` and `-3`, `0`; `probe_4653_strict.py` covers dictionary, `null` and missing under strict; `probe_4653_strict_float.py` covers the two floats under strict; `probe_4653_matrix.py` is the 17-shape full table (indirect references included, every warning recorded). The head source is the GitHub head tarball unpacked into the record folder under `.yan/`; base is a checkout at `4b6ca7cb`. The `_read_stream_data` of merge commit `4fcd75e0` is line for line identical to this snapshot; point `$head` at a checkout of the merge commit and rerun the five probes: the output is the same except for the printed `pypdf` path (`runs/*-merged.txt`).

On base, the six lines of `probe_4653_length.py` look like this (the first `pypdf from:` line omitted):

```text
dict     FAIL TypeError: '>=' not supported between instances of 'DictionaryObject' and 'int'
name     FAIL TypeError: '>=' not supported between instances of 'NameObject' and 'int'
bool     FAIL TypeError: '>=' not supported between instances of 'BooleanObject' and 'int'
string   FAIL TypeError: '>=' not supported between instances of 'TextStringObject' and 'int'
array    FAIL TypeError: '>=' not supported between instances of 'ArrayObject' and 'int'
null     FAIL TypeError: '>=' not supported between instances of 'NullObject' and 'int'
```

On head all six lines read `OK  contents=ContentStream ops=3`, each preceded by one `/Length is not an integer @pos=…` warning, where `@pos` is the byte position in the stream (254, 243, 236, 236, 239, 236 in order), not the length itself. `probe_4653_float.py` throws `TypeError: argument should be integer or None, not 'FloatObject'` for `19.0` and `19.5` on base and prints `OK` for all four rows on head (`-3` and `0` included). `probe_4653_strict.py` also matches the text: on head the three `strict=False` rows are all `OK ContentStream`, and under `strict=True` the `dict` and `null` rows are `FAIL PdfStreamError: Stream length is not an integer` while the `missing` row is `Stream length not defined`; on base the `dict` and `null` rows stop at `TypeError` in both modes. In `probe_4653_strict_float.py`, the two `False` rows on head are `OK ContentStream 3` and the two `True` rows are `FAIL PdfStreamError Stream length is not an integer`, while all four rows on base are `TypeError`. `probe_4653_matrix.py` prints `ok` for all 17 shapes on head, with `warns=[]` only on `int 19`, `negative int -1`, `indirect->19` and `indirect dangling`, and one `/Length is not an integer` warning on every other row; on base the same four rows are the only `ok` ones, the other thirteen are all `TypeError`.

Upstream: `py-pdf/pypdf`, [#4653](https://github.com/py-pdf/pypdf/pull/4653), parent commit [`d203d848`](https://github.com/py-pdf/pypdf/commit/d203d848c338aecf70806b852a69a1d2096dc7e1), merge commit [`4fcd75e0`](https://github.com/py-pdf/pypdf/commit/4fcd75e0010de3770d3f0b12f0eab0ea0e19e389).
