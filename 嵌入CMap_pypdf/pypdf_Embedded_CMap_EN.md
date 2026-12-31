# pypdf's embedded CMap: codespace has a range, mappings is empty

A Type 0 font can embed its encoding table directly in `/Encoding` (ISO 32000-2 §9.7.6). Here is the CMap fragment from #4379:

```text
1 begincodespacerange
<0000> <FFFF>
endcodespacerange
1 begincidrange
<0000> <FFFF> 0
endcidrange
```

Calling `_parse_embedded_cmap` on the head of #4611, `264adf30`, on 2026-12-31 gives:

```text
{'codespacerange': {b'\x00\x00': b'\xff\xff'}, 'mappings': {}}
```

The codespace range is read out, and the mapping table is empty. The empty dictionary corresponds to two different failures: one is the syntactic scope of this version's parser — the CID mappings common in `/Encoding` are not part of this step; the other is a state machine defect — a missing `endcodespacerange` swallows the following bfchar section, which `8d46681` fixed.

The result was rerun with `264adf303bd25ead539cf43a3739b21ecc4901e5`; `ee5aec81` (12-17) and `471417be` (12-18) are review snapshots, kept only as before and after of the fix.

## Scope of the grammar: only bfchar/bfrange

`_parse_embedded_cmap` passes the stream to `_parse_cmap_lines`, where `process_cm_line` recognises `beginbfchar`/`beginbfrange`. The common form of `/Encoding` on a Type 0 font, though, is `begincidrange`/`begincidchar`, which map character codes to CIDs; the `usecmap` operator is not taken as an inheritance instruction either. The docstring of `_parse_embedded_cmap` in the current source says it plainly: only the bfchar/bfrange sections this step needs are parsed, and cidchar, cidrange and the usecmap operator are left to codec integration.

`begincidchar` also yields empty mappings. `usecmap` needs its own look: the probe puts a `beginbfchar` after it and gets `{b'A': 'A'}` — that is the following bfchar section doing the work, not usecmap taking effect.

Keep the two spellings apart: `/UseCMap` is an entry in the stream dictionary, and the current implementation iterates along that chain, parent CMap applied first, child overriding, with a `seen` set to stop cycles; `usecmap` is a line of operator in the CMap body that `process_cm_line` does not handle, so that line is simply skipped. Mapping keys stay as raw bytes: `<41>` and `<0041>` are not folded into one.

This scope was not an oversight. The PR originally bundled parsing, Type 0 wiring and `/W` width handling into 700-odd lines; the 12-08 review asked to split it, and PJBrs suggested first parsing the embedded CMap into a dictionary and reusing the `/ToUnicode` helpers, so the PR shrank to a single step. The 12-17 comment (`discussion_r4962440187`) asked whether cidchar/cidrange were left for later; the author confirmed and wrote the scope into the docstring; the same comment also reported the missing end marker of the next section. The 12-17 review record lists this as the only substantive item of that round; PJBrs's four items from the same round had been addressed earlier.

The consequence of that chain is what #4379 reports: when a Type 0 font's `/Encoding` is an embedded CMap stream, `_parse_encoding` only knows predefined CMap names, so the stream falls back to `StandardEncoding`, the two-byte character codes are read one byte at a time, and `extract_text()` puts a NUL before every character.

Parsing the embedded CMap is the first step before wiring it in; the tests for this step are in `tests/test_cmap.py`: `keeps_codes_of_different_lengths` asserts `<41>` and `<0041>` become two keys, `b'A'` and `b'\x00A'`; `follows_use_cmap`, `resolves_indirect_use_cmap`, `stops_at_use_cmap_cycle` and `ignores_non_stream_use_cmap` cover the `/UseCMap` paths; `missing_endcodespacerange_keeps_bfchar_section` pins the state machine fix below. The PR description also mentions two mutations: reversing the order in which the `/UseCMap` chain is applied fails `follows_use_cmap`; skipping normalization fails the new parse tests.

## The state machine: one missing end marker swallows the lines after it

The second failure is in the state of `_parse_cmap_lines`. It uses `in_codespace_section` to record whether it is still inside the codespace section: in `ee5aec81`, after `begincodespacerange`, if there is no `endcodespacerange`, every following line goes to `_parse_codespace_range_line` and `continue`s; the `beginbfchar` line and its mapping lines are discarded as codespace data.

Change the input to:

```text
1 begincodespacerange
<0000> <FFFF>
1 beginbfchar
<41> <0041>
endbfchar
```

`ee5aec81` returns empty mappings and logs `Skipping invalid codespace range b'41   0041'.`. `8d46681` adds a reset in `_parse_cmap_lines`: while still in the codespace section, if the line contains a keyword of a following section (`beginbfchar`, `beginbfrange`, `begincidchar`, `begincidrange`, `usecmap`), first set `in_codespace_section` back to false, then hand the line to `process_cm_line`:

```python
if any(marker in line for marker in _CMAP_SECTION_STARTS):
    # A missing endcodespacerange must not swallow the
    # sections that follow it.
    in_codespace_section = False
```

`471417be` and the current `264adf30` both return:

```text
{'codespacerange': {b'\x00\x00': b'\xff\xff'}, 'mappings': {b'A': 'A'}}
```

| input | `ee5aec81` | `471417be` / `264adf30` |
| --- | --- | --- |
| `begincidrange` (the #4379 fragment) | empty mappings | empty mappings |
| `begincidchar` | empty mappings | empty mappings |
| `usecmap` operator + bfchar | `{b'A': 'A'}` (from the bfchar) | same |
| missing `endcodespacerange` + bfchar | empty mappings + warning | `{b'A': 'A'}` |

In the same round the shared line loop changed in a few more places: `/ToUnicode` goes through the same line parser, so `%` line comments get stripped; the review compared a `/ToUnicode` CMap with `%` comments — base logged 3 broken-line warnings, head returned `{'\x01': 'A'}` cleanly. `/UseCMap` parsing changed from recursion to iteration with a `seen` set, so a cycle in the chain cannot loop forever. Codespace line validation also landed in the same round: `_parse_codespace_range_line` takes tokens pairwise and checks `_check_token_length`, equal lengths at both ends and `low <= high`; a one-byte against a two-byte range such as `<41> <0041>` is rejected with `Skipping invalid codespace range`, which is where the warning above comes from.

## The fix and its scope

`8d46681` fixes the state machine; it does not complete the grammar for cidchar/cidrange/usecmap. The docstring on the current head still leaves all three to codec integration, and the PR description also lists cidchar/cidrange and the `usecmap` operator as not handled yet. This step's coverage ends at bfchar/bfrange.

Wiring is another layer: searching the current source, `_parse_embedded_cmap` has only its definition and test calls, and `_parse_encoding` does not call it. The PR description also says `_parse_encoding` is not changed — Type 0 wiring and the issue's `/W` width handling are follow-up PRs; the text extraction path of #4379 is unchanged, and the issue is still OPEN. The first line of the PR description still says `Closes #4379`, and the 12-18 review comment has already asked the author to sync that line.

Locally on `471417be`, `tests/test_cmap.py` and `tests/generic/test_font.py`: 128 passed, 29 deselected; `ruff` and `mypy` clean, and the head at the time had all 19 CI checks green. The returned codespace range is for now only parsed out; how to use it is up to the codec that comes later.

## Later heads

The 12-22 commit changed how the embedded CMap reads its data, to avoid caching (`_get_data_without_caching()`), keeping the main font stream's behaviour unchanged. `6ea6bcda` on 12-29 added a fallback: when `/ToUnicode` points to a non-existent indirect object, the earlier head only checked `None` in `_parse_to_unicode`, and the dangling `IndirectObject` garbled the text of files like `crazyones.pdf`; it now uses `is_null_or_none(...)` and adds a regression test asserting `The Crazy Ones` extracts cleanly. `264adf30` merged main on 12-30; the author wrote under the PR that all 18 review threads were resolved and it was mergeable. As of 12-31 the PR is still OPEN, with no merge commit.

**The same empty `mappings` comes once from a grammar that is not implemented and once from a section that got swallowed; telling them apart says whether to wait for a follow-up PR or to fix the state machine.**

## How to reproduce

The probe is kept verbatim in `probe_4611_cid_check.py`. At the repository root, point at the current head's source folder (this round's temporary copy is under `.yan/`), then run:

```powershell
$env:PYTHONPATH = '<pypdf checkout at 264adf30>'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B <article-folder>\probe_4611_cid_check.py
```

The first line, `pypdf:`, must point at `pypdf/__init__.py` under that folder, which confirms that site-packages was not imported by mistake. Point `PYTHONPATH` at the `ee5aec81` tree or the `471417be` tree to rerun the old snapshots; the missing-end-marker item is still empty on `ee5aec81` and restored from `471417be` on.

Upstream: `py-pdf/pypdf`, [#4611](https://github.com/py-pdf/pypdf/pull/4611), review snapshot [`471417be`](https://github.com/py-pdf/pypdf/commit/471417be84b493c23455fba2c6c49a1b0e29169f) (parent commit [`a38eacde`](https://github.com/py-pdf/pypdf/commit/a38eacde0794157bc45c216e666177f1287cd047)), state machine fix [`8d46681`](https://github.com/py-pdf/pypdf/commit/8d46681d60db2c8eecc31701c926f55057619fc4), current head [`264adf30`](https://github.com/py-pdf/pypdf/commit/264adf303bd25ead539cf43a3739b21ecc4901e5); the PR is open, with no merge commit.
