# Half a unit too wide: pypdf's Type3 rounding window swallows a real space

`(A) Tj 1 0 Td (A) Tj` — two A's, one Type3 font. On main, `extract_text()` outputs `A A`; on the head of [#4664](https://github.com/py-pdf/pypdf/pull/4664) (`28ef7ad2`), it outputs `AA`. The 0.5 em gap between the two A's is eaten as rounding error.

The PR fixes #4663: since 7.3.0, a PDF with a Type3 font grows spaces inside words in `extract_text()`, where 7.2.0 still gave the whole sentence. The fix adds four conditions in `_handle_td` (`_text_extraction/_text_extractor.py:417-420`): an integer `Td` move that lands inside any one of them is treated as "the glyph advance was rounded up" and no space is inserted. The widest of the four conditions was given a window twice as wide as it needs.

## What the four conditions let through

```python
if self.font.sub_type == "Type3" and ty == 0 and tx.is_integer() and 0 < str_widths < tx < str_widths + 1:
    # Type3 text can use rounded glyph positions with fractional advances.
    # This move is consistent with rounding up the width, so it is not a word gap.
    return tx
```

`tx` and `ty` are the operands of `Td`; `str_widths` is how far the text pen moved after the previous `Tj` (`compute_str_widths` divides the accumulated advance by 1000 into text-space units). The return value of `Td` becomes the "already drawn width" in the next comparison: when `Tj` arrives, `crlf_space_check` compares the move with `(spacewidth + str_widths) * scale_prev_x` and inserts a space only when it is large enough. Returning `tx` replaces `str_widths` with `tx`; `(spacewidth + tx) * scale` is greater than `tx * scale`, so no space is inserted.

For an integer `tx`, `str_widths < tx < str_widths + 1` is equivalent to `tx = ⌈str_widths⌉`: the move is exactly the advance rounded up, and the excess is the remainder of rounding, not a gap between words. That is what the code comment's "rounding up the width" means.

The PR's own new test `test_type3_rounded_td_preserves_word_spacing` puts three moves on one line: after an advance of 1.25 (`/Widths [500]`, `Tf 5`), `Td 2`, `Td 3`, `Td 1` in that order. 2 is 0.75 above the advance and is suppressed as rounding; 3 is a real word gap and gets a space; 1 is below the advance, so it does not trigger this condition and it would not get a space anyway. head expects `AA AA`; base gives `A A AA`. If the window were tightened to half a unit, this `Td 2` would have to become a rounding example too (say advance 1.6 with `Td 2`, difference 0.4).

Also, `str_widths` is computed after multiplying by `Tz` (horizontal scaling) while `tx` is not, so the window is an absolute 1 unit: under `50 Tz` with advance 0.625, `Td 1` is suppressed all the same. The same rounding mechanism has no counterpart in `Tm` per-glyph absolute positioning or in numeric offsets of a `TJ` array; neither showed a victim in the 102 corpus files, so they stay in the review records and did not go into the comment.

## The largest error in the attachment is exactly 0.5

The attachment `type3_repro.pdf` (#4663) has 1 page and two Type3 fonts (`/FontMatrix [0.0005 0 0 0.0005 0 0]`), one `Tj` per glyph followed by an integer `Td`. 7.2.0's plain output is the whole sentence `The most capable AI models could raise serious risks to global security and safety`; 7.3.0 and base give `The  most c apa b le AI mod e ls c ould  rais e  seri ous  risk s  to g l oba l  sec u rity  and  s afe ty`.

This is collateral from #4495: since 7.3.0, Type3 `/Widths` are scaled by `FontMatrix[0] * 1000` and keep fractions, so advances go from integers to values like 0.585, 1.5, 1.833. Producers write integer `Td`, and `tx - advance` can reach 0.5, larger than this font's word-gap threshold (`spacewidth`, 0.475 × space width × font size / 1000; here the two fonts give 0.556 and 0.278 units), so base inserts spaces inside words.

Counting on head the `Td` moves hit by the four conditions: 76 of 82 hit, and the distribution of `tx - str_widths` is:

| tx − str_widths | count |
| --- | --- |
| 0.001 | 4 |
| 0.166 | 6 |
| 0.167 | 1 |
| 0.332 | 31 |
| 0.334 | 9 |
| 0.415 | 10 |
| 0.500 | 15 |

The maximum is exactly 0.5 — the upper bound of rounding to an integer. Half a unit holds all 76.

![tx − str_widths over the 76 hits in type3_repro.pdf: bar height is the count, the green zone (0–0.5) holds all 76, the red zone (0.5–1) is the extra half unit #4664's window takes in; 0.5 is where the synthetic case's 0.5 em gap sits](assets/fig1_window.png)

## What fits in the window

The condition is `< str_widths + 1`, twice as wide as 0.5: any integer move with `tx - advance < 1` counts as rounding. The threshold at which base inserts a space is `tx - advance >= spacewidth`, so what this condition actually rewrites is the stretch `spacewidth <= tx - advance < 1` — whenever `spacewidth` is under 1 unit (small font size, or a narrow space; `Tf 12` with a space of 250 works out to 1.425), the window holds a stretch of gap far wider than real rounding error that base would have taken for a word gap.

Sweep the advance on a two-glyph synthetic Type3 PDF (`/FontMatrix [0.001 0 0 0.001 0 0]`, `1 Tf`, `12 0 0 12 72 700 Tm`, `(A) Tj 1 0 Td (A) Tj`, `/Widths` from 100 to 1000):

| advance | base | head | tx − advance |
| --- | --- | --- | --- |
| 0.1 | `A A` | `AA` | 0.9 |
| 0.4 | `A A` | `AA` | 0.6 |
| 0.5 | `A A` | `AA` | 0.5 |
| 0.8 | `A A` | `AA` | 0.2 |
| 0.9 | `AA` | `AA` | 0.1 |

The `/Widths [500]` row is a 0.5-unit gap: advance 0.5, `Td 1`, the two glyphs are 1 unit (12 pt) apart and the 0.5 left between them is 0.5 em, a normal space between words. base and 7.2.0 both give `A A`, head gives `AA`. The 0.9 row is the same on both sides because 0.1 is already below `spacewidth`, so base would not insert a space anyway.

## Tightening to half a unit

Change the upper bound from `< str_widths + 1` to `<= str_widths + 0.5`: plain output for the attachment is still the correct sentence; in the same sweep, rows with advance 0.1–0.45 go back to base's `A A`, and 0.5 and up stay `AA`.

There is one thing on each side of the 0.5 line: the attachment has 15 hits with `tx - str_widths` exactly 0.5 (advance 1.5, `Td 2`), which must be rounding; and in the synthetic case above, a real 0.5 em gap sits at exactly 0.5 too. Strictly less than 0.5 shuts those 15 hits out — measured output goes back to `The most c apable AI models c ould rais e serious  risk s  to global sec urity  and s afety`; the closed interval lets this synthetic case in. So the comment only says "tightening the bound to `<= str_widths + 0.5` would still fix it" — which side of the remaining boundary to take is the author's call.

> Also, `tx < str_widths + 1` accepts a move up to one full text-space unit above the advance, which can swallow a real gap for small advances: … In the attached PDF, `tx - str_widths` reaches at most `0.5` (exact half-unit), so tightening the bound to `<= str_widths + 0.5` would still fix it.

## Not hit in 102 Type3 corpus files

Filtering the PDFBox corpus for PDFs with at least one page carrying `/Subtype /Type3` gives 102 files; run base and head on each: plain output changes in 3, layout in none (the patch does not touch layout). Among the three, `PDFBOX-2137-0.pdf` loses spaces inserted by rounding error (`Cl ass` → `Class`, `C:\Output \TestDoc.PDF` → `C:\Output\TestDoc.PDF`); the other two are Type3 fonts that cannot be interpreted (no ToUnicode, glyph names `/Gxx`, all placeholder codes), unreadable on both sides. None is a counterexample where real words get glued together.

That is, the 0.5 em gap the window swallows appears only in the synthetic case; none of the 102 real files has that input.

## How to reproduce

Run the same script on both trees with `PYTHONPATH` pointing at the tree root, checking `PYPDF_FILE` first (the default `python` here imports the released package from site-packages; without pointing it the two trees run the same code). The script uses `PdfWriter` to build a one-page two-glyph Type3 PDF (the font dictionary carries `/FontMatrix`, `/Widths`, `/CharProcs` and `/Encoding`); changing only `/Widths` gives each row of the sweep table. Download the attachment from #4663 and extract once in plain and once in layout; keep a copy of 7.2.0's and 7.3.0's `pypdf/` and point `PYTHONPATH` at each the same way to compare the two sentences. The 102 files are those selected from the PDFBox corpus by `/Subtype /Type3`, at most the first 40 pages each, run through both modes on base and head and compared.

## Where the window's width comes from

The direction of this fix is right: after 7.3.0 Type3 advances carry fractions, and the remainder of an integer `Td` gets taken for a word gap. `0 < str_widths` rules out moves with no advance, `ty == 0` rules out line breaks, `tx.is_integer()` rules out fractional `Td`, leaving only "an integer move slightly above the advance". The only problem is setting "slightly" to 1 unit: the upper bound of the error in the attachment's 76 hits is 0.5, while the code opened the window as for rounding up (anything below 1).

**How wide a window should be comes from the largest error in the evidence, not from a wider assumption.**

The comment went out on 12-18 inline at `_text_extractor.py:417`, and the same passage points out that layout mode still gives the 7.3.0 gibberish on this attachment (that is `_fixed_width_page.py`'s own rounding logic, which the patch does not touch). As of 12-20, the PR is still OPEN, the head has not moved, and there is no reply.
