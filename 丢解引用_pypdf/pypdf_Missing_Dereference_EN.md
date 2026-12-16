# A missing dereference: the TypeError inside a pypdf tolerance PR

A one-page PDF whose trailer says `/Size 4 0 R`. `PdfWriter(clone_from=reader)` throws `TypeError: '>' not supported between instances of 'int' and 'IndirectObject'`.

[#4651](https://github.com/py-pdf/pypdf/pull/4651) sets out to tolerate another kind of trailer: one without `/Size`. On main, `clone_reader_document_root()` reads with `reader.trailer["/Size"]`, and a missing key throws a bare `KeyError` ([#4650](https://github.com/py-pdf/pypdf/issues/4650)); `PdfReader` has just handed the page over, and `PdfWriter` dies on the clone path. The fix swaps that line for `.get()`, and the missing key indeed stops throwing; the same-line swap also drops one more thing: the dereference.

## One line replaced, two things

base (`2a69aa1e`) at `_writer.py:1413`:

```python
trailer_size = cast(int, reader.trailer["/Size"])
if len(self._objects) > trailer_size:
```

The PR's old head (`ba43afa9`), same line:

```python
trailer_size = cast(int, reader.trailer.get("/Size", 0))
```

`len(self._objects) > trailer_size` is a guard: the object count in the trailer is what the file claims about itself, and if the number cloned out exceeds it, the trailer is lying — non-strict mode logs a warning, strict mode throws `PdfReadError`. For that comparison to hold, `trailer_size` has to be an integer.

`DictionaryObject` does not override `.get()`; what you get is `dict.get`: the key present, the value returned as it is, and when the value is an indirect reference, what comes back is the `IndirectObject` itself. The library does have an explicit `raw_get()` for the raw value (`_data_structures.py:571`); `.get()` likewise does not dereference, it just does not carry that meaning, and the swap happens quietly. `__getitem__`, by contrast, explicitly dereferences (`generic/_data_structures.py:626`):

```python
def __getitem__(self, key: Any) -> PdfObject:
    return cast(PdfObject, dict.__getitem__(self, key).get_object())
```

PDF values are often indirect references. `[]` resolves them on the way out; `.get()` does not. The one-line swap therefore carries two things: missing-key tolerance is the PR's intent, and the lost dereference comes along for the ride. `cast(int, ...)` is only for the type checker; at runtime it passes everything through.

The consumer that receives the unresolved value ends up in one of two fates: comparisons and arithmetic throw `TypeError`; `==` and `!=` do not throw — they are always true or always false, and the branch quietly goes wrong. This case is the first kind.

![The same /Size 4 0 R: base's subscript read follows the arrow to the object itself, 3; the old head's .get() hands the reference itself to the guard comparison and dies on the spot; the new head dereferences first, then type-checks, non-integers to 0; the three rows match the three columns of the table below](assets/fig1_dereference_paths.png)

## Three trees, eleven shapes

Write `/Size` in eleven shapes and run `PdfWriter(clone_from=reader)` on three trees — base, the PR's old head, the PR's new head:

| `/Size` shape | base | old head | new head |
| --- | --- | --- | --- |
| missing | `KeyError` | OK | OK |
| direct `6` | OK | OK | OK |
| direct `6.0` | OK | OK | OK |
| direct `/Bad` | TypeError·NameObject | TypeError·NameObject | OK |
| direct `(6)` | TypeError·TextStringObject | TypeError·TextStringObject | OK |
| direct `null` | TypeError·NullObject | TypeError·NullObject | OK |
| direct `true` | TypeError·BooleanObject | TypeError·BooleanObject | OK |
| indirect → `6` | OK | TypeError·IndirectObject | OK |
| indirect → `6.0` | OK | TypeError·IndirectObject | OK |
| indirect → `/Bad` | TypeError·NameObject | TypeError·IndirectObject | OK |
| indirect → dangling | TypeError·NoneType | TypeError·IndirectObject | OK |

The full `TypeError` message reads `'>' not supported between instances of 'int' and 'IndirectObject'`; the second type is the type of the unresolved value, named right in the message.

The three groups each say one thing. The "missing" row is the PR's intent: base throws `KeyError`, and after `.get()` the guard check runs. The "indirect → `6`" and "indirect → `6.0`" rows are the regression: base resolves the number with `[]`, and cloning and writing back both succeed; the old head takes the `IndirectObject` itself into a size comparison. Input base handles, the PR cannot — the regression lives here. The other six rows, base throws on them too, and the new head passes them all: whatever resolves to a non-integer is treated as 0.

Treating it as 0 is not a new invention. The reader reads the same `/Size` with `.get("/Size", 0)` too, followed by an `isinstance` check (`_reader.py:268-273`); non-integers all become 0. The fix hands the reader's own convention over to the writer.

The corpus was scanned too: 3,796 files, `/Size N N R` hits 4, only 1 of them in a trailer (`PDFBOX-4030-0.pdf`), pointing at an object that does not exist — both trees crash. Real samples that are indirect and resolve to a number: 0. Table 15 of 32000-1 already requires `/Size` not to be an indirect reference, but malformed input is exactly the class this PR wants to tolerate, and the regression happens on its own turf.

Reproducing it needs no real file: a one-page PDF, the trailer written as `<< /Root 1 0 R /Size 4 0 R >>`, object 4's body is `3` — that is what `_pdf_with_indirect_trailer_size` in the PR's new test builds; on the old head the clone throws the `TypeError` from the top of this article, on base one page comes out fine. When comparing trees, point `sys.path` at the worktree and print `pypdf.__file__` to check: a default `python` imports the released version from site-packages, and the two trees end up running the same code.

## What the comment said

12:53, an inline comment on `_writer.py:1413`, three parts: name the mechanism — `.get()` does not dereference, an indirect `/Size` clones on base and throws `TypeError` on the head; note that adding only `.get_object()` is not enough — what resolves out can still be a name, a string, a float, or `None` (a dangling reference), and `/Size /Bad` crashes on the comparison even after dereferencing; and give the fix, following the reader's convention, dereference first, then type-check:

```python
trailer_size = reader.trailer.get("/Size", 0)
if isinstance(trailer_size, IndirectObject):
    trailer_size = trailer_size.get_object()
if not isinstance(trailer_size, int):
    trailer_size = 0
```

## A little over an hour later

14:40, the fix commit lands on the branch, the same shape as the snippet in the comment, and the reason goes into a code comment: `/Size` may be an indirect reference, what resolves out may still be a name, a string, a float, or `None`; the reader treats every non-integer as 0, and so does this. 14:42, the author writes: `You are right on both counts, and that is my regression.` Both points right, and a regression he introduced.

The author also volunteers one line: `I have not added a regression test for the indirect case yet, and I would rather say that than imply coverage I did not write.` 14:51, the test lands: two cases in `tests/test_writer.py`, an indirect `/Size` that resolves to a number and one that resolves to nothing, each cloned, written back, and read once. The second message: `Added the regression test, so the promise in my last comment is kept.`

Holding those two cases against the table above: the first is red on the old head and green on base — a regression test; the second (the dangling reference) is red on both base and the old head, `[]` resolves it to `None` and it still crashes on the comparison, and only the new head turns it green. Eleven shapes re-run on the new head (`b8ecd2b3`), all OK: the author's cases cover two rows of the table, and the other nine pass too — missing and direct integers go through the original path, the remaining seven go through dereference and the type check into 0.

## The same mechanism in another form

In [#4647](https://github.com/py-pdf/pypdf/pull/4647) (append tolerating annotations whose objects are missing), the same mechanism changes shape. The head's `_writer.py` dereferences `/A` first:

```python
action = ano.get("/A")
if isinstance(action, IndirectObject):
    action = action.get_object()
```

The check right after uses `action.get("/S") != "/GoTo"` to test for GoTo. `/A` got its reference resolved, so the author knows the pattern; `/S` did not. When `/S 6 0 R` points at `/GoTo`, `IndirectObject != "/GoTo"` is always true, the GoTo branch is silently skipped, the annotation is cloned exactly as it is, and no exception is raised. That is the fate of the `!=` form.

But this one was not posted. The wrong-page consequence only shows when `/D` uses an integer page index (`/D [1 /Fit]`), and 32000-1 requires the first element of a local GoTo destination to be an indirect reference to a page object — integer page numbers are only for remote go-tos. Re-verified with the conformant `/D [7 0 R /Fit]`, base and head both write back and read to the same page. Only the malformed combination regresses, corpus samples 0 — filed, comment not sent.

The library has one older instance of the same thing: `add_form_topname` at `_reader.py:1880` also feeds `.get("/Size", 0)` into arithmetic, older than this PR.

## How to scan for it

When scanning a diff, every new `.get(` is worth one look against the old line it replaced: if it came from `d["…"]`, walk that value downstream — compared, used in arithmetic, or only tested for equality. Samples are easy to build too: write the value as `N 0 R`, pointing at an integer, a name, a string, and a float, one each, plus one dangling; run the public entry on all three trees, and whichever cell changes color is visible at a glance.

Swapping `[]` for `.get()` does stop the missing key from throwing; the same line also drops a dereference, and an indirect `/Size` goes from cloneable to `TypeError`. **One line replaced can be a fix and a regression at the same time, and the test only watches the first one.**

A little over an hour after the comment went out, the fix and the test had landed. #4651 awaits maintainer review; #4647 is filed.
