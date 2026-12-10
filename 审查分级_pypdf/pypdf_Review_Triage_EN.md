# Three review comments on pypdf: one stayed, one was downgraded, one was withdrawn

On December 8, a pypdf PR appeared that recovered an encoding from an embedded TrueType font ([#4609](https://github.com/py-pdf/pypdf/pull/4609), fixing #4591). I read the patch and left three things that had to be fixed before merge. By the next day only one of them survived as written: one dropped to an optional suggestion, and one I withdrew myself.

| Comment | Repro | Outcome |
| --- | --- | --- |
| `/FontFile3 /Subtype /OpenType` indexed directly, `KeyError` | Conforming input, reachable code path, no real file | Kept; the author accepted a fallback lookup |
| Second `get_encoding()` overwrites the embedded encoding when `/ToUnicode` is absent | Only reproduces on a mixed sample missing four required keys | "Overwrites" withdrawn; only the duplicate work stands |
| Under strict mode the font stream error surfaces first | Both trees raise `PdfReadError`, only the order differs | Downgraded to test coverage; the guard went back |

Withdrawal was not a matter of noticing a mistake. The comment I withdrew was the one I could reproduce on the spot; what was wrong was the sample I reproduced it with.

## Kept: `/FontFile3 /Subtype /OpenType` breaks `extract_text()`

The patch routes "get the encoding from the embedded font" into a new function in `_cmap.py`. To pick a parser it does this:

```python
font_file_handlers[font_sub_type]
```

The table has three keys: `Type1`, `TrueType`, `/Type1C`. The first two carry no slash, the third does, which is suspicious on sight. PDF 1.7 Table 126 allows `/FontFile3` with `/Subtype /OpenType`, and lists three cases: programs with `glyf` in a TrueType (or CIDFontType2) dictionary, `CFF ` with CIDFont operators in a CIDFontType0 dictionary, and `CFF ` without them in a Type1 (or CIDFontType0) dictionary. Arlington's machine-readable model is finer still and splits by font dictionary: a TrueType dictionary's `FontFile3` allows only `[FontFile3OpenType]`, so `/OpenType` is the one legal value in that cell.

With an embedded Noto Sans subset whose font stream is switched to `/FontFile3 /Subtype /OpenType`, main still extracts text (wrong text); this PR's tree raises `KeyError: '/OpenType'` outright.

Being reproducible is not enough. The path also has to be reachable. The entry sits at `_cmap.py:98` and requires either "Type1 without `/Encoding`" or "symbolic TrueType"; non-symbolic TrueType and MMType1 never enter the function. So map the sample onto the entry before drawing a conclusion.

The third check is a real file. `/OpenType` appears zero times in `resources/` and `tests/pdf_cache`. `pdf-issues#713`'s `type.pdf` really is `/FontFile3 /Subtype /OpenType`, but it hangs under a Type0→CIDFontType0 composite font, never reaches this table, and both trees extract `'abc '` from it. Reproducible, reachable, conforming input — and no simple font in the wild is written this way yet. I sized the comment accordingly: `== "Type1C"` plus a guard also kills the `KeyError`, and the PR does not have to support `/OpenType` to be correct. The author replied on December 9 that Table 126 does include TrueType dictionaries and `/OpenType` can route to the new function. That comment stayed.

## Withdrawn: the encoding gets overwritten when `/ToUnicode` is absent

The patch contains this:

```python
if not (encoding and character_map):
    encoding = self.get_encoding(...)
```

Without `/ToUnicode`, `character_map` is always empty, the condition is always true, and `get_encoding()` runs a second time. The second pass takes the core-font branch, the standard encoding overwrites the first pass, and whatever was derived from the embedded font is gone.

My sample was the core font name `/Helvetica` with an embedded Type1 (`dup 65 /alpha put`). Three trees, three results: main gives `α`, the PR tree gives `A`, an untouched baseline gives `A`. It looked like a clean functional regression, and the phrase "the embedded font is overridden by the standard font" went into the review text.

The sample was the problem. Can a standard 14 font be embedded? 32000-2's erratum (Table 109) says yes — "specifying them enables a standard font to be overridden" — and the NOTE in 9.8.1 says the descriptor fields point at the embedded program. But the same line carries half a sentence more: FirstChar, LastChar, Widths and FontDescriptor must be present or absent together. My sample had `/FontDescriptor` (with `/FontFile`) and no `/Widths`. That is a mixed state, outside the specification.

Fill in all four keys and rerun: main, the PR tree and the baseline all print `α`. Nothing changes. The overwrite only happens on non-conforming input, so "functional regression" does not hold.

I posted a correction, withdrew "overwrites", and kept the other half: without `/ToUnicode`, `get_encoding()` does run twice, and each pass hashes the whole font program. On a 10 MB program that is 7.95 ms and 0.03 ms. `if not encoding` makes it run once. I verified that change: 291 real fonts compared three ways across five fields, no differences; 2606 passed in the full suite; 421 calls, none returning empty. The author later agreed `if not encoding` is cleaner, but it is an optional optimisation, not a merge condition.

## Downgraded: who raises first under strict mode

The third comment is subtler. The patch replaced the `try/except PdfReadError` at `generic/_font.py:419` with a bare `isinstance`. I changed the sample's `/FontFile2 7 0 R` to the non-existent `8 0 R`: main still extracts text under `strict=True` (warns, skips), while the PR tree raises `PdfReadError: Could not find object.`

At first I wrote "strict regression" too. Only on rechecking did it turn out that both sides expect `PdfReadError`; the difference is who raises first. Main logs the font error at `0xfcc4` and hands the test a wrapper from the content stream, `Error reading PDF file.` The PR tree lets the font error bubble up. Swap the guard back and the same file swaps messages.

So this is not a behavioural regression: it is that the strict branch of the test from #2995 no longer reaches the content stream. Whether strict mode should raise on a broken font stream is a contract call for the maintainers. The author replied `I'm putting it back.` on December 9, and the guard went back.

The same day I also lowered the severity of a smaller comment: `if not font_descriptor.font_file` looks like it treats a stream with only `/Length`, no `/Length1` or `/Filter`, as falsey (streams read by pypdf do not keep `/Length`, so `bool(stream)` is the dictionary length). But Table 127 requires `/Length1` for Type1/TrueType and `/Subtype` for `/FontFile3`, so a conforming stream is never falsey; across 63 readable PDFs and 243 font streams in `resources/`, not one was missing. Only non-conforming files can trigger it. That one became a nit.

## The next day's patch: two comments, not more

At noon on December 9 another patch came into view: [#4615](https://github.com/py-pdf/pypdf/pull/4615), which treats a non-integer trailer `/Prev` or `/XRefStm` as absent. The direction is right: PDF 1.7 Table 3.13 and 32000-2 Table 15 both require `/Prev` to be a direct integer, and reading it with `raw_get()` instead of `[]` sidesteps the loop where the xref is dereferenced before it has been read.

But the same mechanism misses one cell: `/XRefStm` inside an xref stream dictionary still goes through `xrefstream["/XRefStm"]`, which dereferences. `/XRefStm 4 0 R` still gives `AttributeError: 'PdfReader' object has no attribute 'stream'` on this PR. It is worth raising because pypdf keeps that path on purpose — #4451 added a test for a real hybrid file produced by Word 2010 and later given an `/XRefStm` by another tool; the file lives in `3472.zip` from Common Crawl. The comment has to be honest about the evidence: that real file's `/XRefStm` is a direct integer, there is no real-world sample for the indirect form, so the argument is "same code, same exception, same class of input", not "a user has already reported this".

There is also a specification trap. `/Prev` must be a direct integer according to 1.7 and 32000-2; the copy of ISO 32000-1:2008 on hand prints "shall be an indirect reference" in Table 15, the exact opposite. The likely explanation is a dropped `not`, but there is no public erratum: the PDF Association's errata site says outright that it does not collect 32000-1 or withdrawn ISO publications, and searching `pdf-issues` for `Prev trailer` returns nothing. So externally I only said "take 1.7 and 32000-2 as the reference", never "the standard is printed wrong".

What went out was a 224-character summary plus two inline comments: one on the missed `/XRefStm` (857 characters, with a note that #4587 is extracting the same block into `_try_read_xref_stm()` and the merge order needs coordinating), one on the warning message carrying `id(self.pdf)` through `IndirectObject.__repr__`, which changes every run and forces substring assertions in tests (314 characters). `/Prev -5` still raising `ValueError: negative seek value` and `2**63` still raising `OverflowError` got one sentence of a footnote at the end of the first comment; the doubled backticks in the docstring, the `TrailerKeys` literals and the test placement did not get mentioned at all.

A few hours later #4587 merged first, #4615 went into conflict, and the maintainer left `Please review the merge conflicts` at 10:59. The note about merge order was not wasted.

Three comments went out on #4609 and one was left the next day. The survivor was not the most severe one — it was the only one that could say all three at once: conforming input, reachable path, a fix that does not overreach.
