# pypdf's literal-string escapes: fixed to the spec, and what goes red is the old expectation

The test suite has a network test that reads the metadata of `tika-935996.pdf` and asserts that `/Creator` is `C:\DEB\6338` and `/Title` is `C:\DEB\6338-6R.PDF`. The literal strings in the file are `(C:\DEB\6338)` and `(C:\DEB\6338-6R.PDF)`, each with a single backslash; the two values in the assertion are the reading the old parser left behind. [#4772](https://github.com/py-pdf/pypdf/pull/4772) changed `read_string_from_stream()` to follow the ISO 32000-1:2008 escape rules, and head `b2786436` reads the two values as `C:DEBł8` and `C:DEBł8-6R.PDF`. In the 2027-01-01 CI, the windows, macOS and Python 3.14 jobs all went red on `test_get_metadata[tika-935996.pdf]`, and the difference is exactly these two assertions.

## Two sentences in the spec

Section 7.3.4.2 of ISO 32000-1:2008 gives two rules for escapes in a literal string: an octal escape is one to three digits, and "high-order overflow shall be ignored"; when the character after a backslash is not in Table 3, "the REVERSE SOLIDUS shall be ignored".

Table 3 lists only `\n`, `\r`, `\t`, `\b`, `\f`, `\(`, `\)`, `\\` and one to three octal digits; when a backslash precedes any other character, the rule says to drop the backslash and keep the character itself. Base's `__ESCAPE_DICT__` has eleven extra entries beyond these: `\/`, `\ `, `\%`, `\<`, `\>`, `\[`, `\]`, `\#`, `\_`, `\&`, `\$`, each mapping to the character itself; what actually moves the result away from the spec is a character with no table entry, and an octal value above 255.

The comment in base `16acf041` quotes the first sentence, while the code goes the other way. A three-digit octal like `\633` is computed as 411; above 255 the code does `txt.append(__BACKSLASH_CODE__)` and `seek`s back to the start (`pypdf/generic/_utils.py:113-118`), reading the backslash and the three digits again as ordinary characters; an unknown escape logs a `logger_warning` and then adds a backslash (`_utils.py:130-135`). Both paths leave in the result what the spec says to ignore. Per the spec, 0o633 is 6×64 + 3×8 + 3 = 411, binary `0b110011011`, and dropping the high bit leaves 0x9B; that is what "high-order overflow shall be ignored" means.

| Literal string | base `16acf041` | head `b2786436` |
| --- | --- | --- |
| `(\400)` | `\400` | `\x00` |
| `(A\777B)` | `A\777B` | `A\xffB` |
| `(\4010)` | `\4010` | `\x010` |
| `(\h)` | `\h` | `h` |
| `(\8)` | `\8` | `8` |

## How one expectation got nailed down

`test_get_metadata` carries `@pytest.mark.enable_socket`, downloads the sample PDF from a GitHub attachment URL, and compares the whole metadata dictionary for equality. The expected `C:\DEB\6338` was the reading measured on this file before the change; once written into the expectation it kept guarding the door for the old implementation.

At 08:55Z on 2027-01-01, Stefan [asked under the PR for a real PDF file and reproduction code](https://github.com/py-pdf/pypdf/pull/4772#issuecomment-8277421126). At 09:27Z the author replied that there is no real file: this one came from auditing code comments against ISO 32000-1:2008 7.3.4.2, and he pasted a synthetic reproduction. At 09:43Z Stefan said the new tests were already failing, so that is a real PDF to observe, and reminded him to cite the ISO number and version. In `fac790b9` the author changed the comment from "PDF reference 7.3.4.2" to "ISO 32000-1:2008, 7.3.4.2".

Once it is done right, the backslashes before `\D` and `\E` are ignored and `\633` keeps its low 8 bits, 0x9B, which is `ł` in PDFDocEncoding. So `/Creator` becomes `C:DEBł8` and `/Title` becomes `C:DEBł8-6R.PDF`. The CI log failure looks like this:

```text
FAILED tests/test_workflows.py::test_get_metadata[...-tika-935996.pdf-expected_metadata0]
AssertionError: assert {'/Creator': 'C:\\DEB\\6338', ...} == {'/Creator': 'C:DEBł8', ...}
```

windows 1 failed, macOS 1 failed, 3.14 1 failed: all three on the same test case, while the remaining pytest jobs were cancelled by fail-fast; an offline run with `-m "not enable_socket"` never reaches it. These tests read a real file, and this red is useful: it puts "what the spec says" and "how this file actually reads" in the same place.

Base's six existing `read_string_from_stream` tests (`exception`, `not_in_escapedict_no_digit`, two line-continuation cases, two octal cases) do not assert the result of an overflow or an unknown escape; `not_in_escapedict_no_digit` only uses `x\y` to trigger a `PdfStreamError` at end of stream. The old reading had no guard in unit tests; its only trace was one expectation on the networked tika metadata. The PR is 3 files, +49/−30 in total.

## Which side is wrong

By 7.3.4.2, head is right. Two other readers confirm it: MuPDF (`fitz`) on the same file gives `creator: C:DEBł8` and `title: C:DEBł8-6R.PDF`, matching head character for character; pdfminer throws `AssertionError: Invalid octal b'633' (411)` at `\633`, since it does not accept octal values above 255. The two backslashes in the assertion are a fossil of the old implementation.

One could also keep only the octal half and drop the unknown-escape change. The author raised that narrower option; tika would then read `C:\DEBł8`, with the backslashes before `\D` and `\E` kept, still not matching 7.3.4.2 and still not matching MuPDF. This file hits both rules at once, and half a change cannot turn it green.

Base's code looks like deliberate leniency: on an unrecognized escape it keeps the backslash and the following character as they are and logs a warning, so old documents come out as close to the original as possible. But `\633` is a legal three-digit octal, not an "unrecognized" one; turning it back into a literal means reading a string like `C:\DEB\6338` the way a Windows path looks. The spec leaves no room for that leniency.

Commit `b2786436` on 2027-01-02 updates the two expectations in `tests/test_workflows.py` and adds a comment beside them: `\D` is ignored, and `\633`, after the high-order overflow is ignored, is 0x9B. The new commit that day is still waiting for CI approval (`action_required`) and has not rerun. The [inline comment](https://github.com/py-pdf/pypdf/pull/4772#discussion_r5115779806) at 09:24Z on 2027-01-01 pointed at the same thing: what is red is the old expectation.

## What head changed

The three changes in `read_string_from_stream()` each answer one of the two rules:

- The octal tail is now `txt.append(int(tok, base=8) & 0xFF)` (`_utils.py:105`). `\400` is a NUL byte and `\777` is 0xFF.
- An escape not in the table falls through to `txt.append(ord(tok))` at the end of the function, which writes the character alone.
- A backslash immediately followed by EOF raises `PdfStreamError(STREAM_TRUNCATED_PREMATURELY)`.

`__ESCAPE_DICT__` used to hold punctuation entries like `\/`, `\ ` and `\%`; this time they are removed: those characters are not in Table 3, going through "ignore the backslash" gives the same result, and the warning goes with them. The line-continuation branch after a backslash was left untouched.

The new `test_read_string_from_stream_escape_sequences` has 11 parameter sets: 4 octal (including `\4010` and `\377`), 4 unknown escapes, 3 existing-escape controls. On head, `tests/test_generic.py -k escape_sequences` gives **11 passed**.

## Which half changes in the corpus

The comparison wraps head's `read_string_from_stream()`: before each read it records the stream position, and after head finishes it seeks back and reads again with base's algorithm, comparing both `original_bytes`. Over 3,834 PDFBox corpus files (under 8 MB), every literal string read is compared; 102 files fail during reading or extraction and are skipped; 13 files differ, and all 13 are in the unknown-escape half: `\'` becomes `'`, `\a74` becomes `a74`, and backslashes in paths drop out. The scan goes through `metadata`, `outline`, `get_fields`, two modes of `extract_text()` per page, and annotation objects on the pages.

An octal overflow in the `\400`–`\777` range never occurs in the corpus, so the 13 differences have nothing to do with `& 0xFF`. `PDFBOX-1490-0.pdf` changes `List of piece ID\'s` to `List of piece ID's`; `PDFBOX-2806-1.pdf` and `PDFBOX-3940-0.pdf` change the metadata path `C:\DATA\HT\HEAR\GI102395.WPD` to `C:DATAHTHEARGI102395.WPD`, and those two are the ones among the 13 whose difference falls in a metadata field; MuPDF gives the backslash-free form for them too. None of the 13 gains a backslash after the change.

## How to reproduce

Run the probe on both worktrees: base is `wt/r14-base` (`16acf041`), head is `wt/r14-4772` (`b2786436`). From the Note repository root:

```powershell
$base = '<pypdf checkout at 16acf041>'
$head = '<pypdf checkout at b2786436>'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B <article-folder>\probe_4772_escapes.py <sample-pdf>   # tika-935996.pdf from this note's .yan folder
$env:PYTHONPATH = $head
python -B <article-folder>\probe_4772_escapes.py <sample-pdf>
```

The first output line is the `pypdf/__init__.py` actually imported. On base `(\400)` reads as `\400` and `Creator` is `C:\DEB\6338`; on head it reads as `\x00` and `Creator` is `C:DEBł8`. This file, written in 1999 by Acrobat PDFWriter 3.02, gets three treatments from three readers on the same `/Metadata`: base keeps the backslashes, head and MuPDF drop them, pdfminer errors on `\633`. Head's test commands:

```powershell
Set-Location $head
python -B -m pytest tests/test_generic.py -k escape_sequences -q -p no:cacheprovider -p no:pyvista
python -B -m pytest tests/test_workflows.py -k "test_get_metadata and tika-935996" -q -p no:cacheprovider -p no:pyvista
```

The first gives 11 passed; the second needs the network to fetch that PDF and gives 1 passed on head.

Upstream: `py-pdf/pypdf`, [#4772](https://github.com/py-pdf/pypdf/pull/4772), parent commit [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48), current head [`b2786436`](https://github.com/py-pdf/pypdf/commit/b2786436ea7c33b707e1859e39fe7395efc69241); the PR is open, with no merge commit.
