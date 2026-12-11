# 62 files or 110 pages: two difference counts for one patch

For the same line-break patch I counted 62 files whose text changed; a second, independent review counted 110 pages, spread across 74 files. Neither number is wrong — the denominator, the unit and the sampling window are all different.

## What the patch decides

[#4621](https://github.com/py-pdf/pypdf/pull/4621) changes the line-break test: when a run of text moves down and its font size shrinks, treat it as a new line rather than a continuation of the same line. It fixes cases like a small heading glued to the end of the previous line. The author supplied four test parameters; on main three fail and one passes — the superscript case already passed.

What has to be guarded against is the other direction: small text inside a line — subscripts, units, footnote markers — being split off as a new line. That judgement can only rest on real files, so I swept a corpus.

## Two counting bases

The corpus is the PDF Association's stressful corpus, `batch1.tgz`, 1.96 GB; the site states that this batch is the JIRA attachments from PDFBOX, and unpacking it gives 3,791 PDFs.

The full-page basis is far slower: a pass over the 3-page basis takes tens of minutes, a full-page pass is measured in hours. So the first round sampled the first 3 pages, to see which files the differences fell in, before deciding whether a full run was worth it.

My sweep is in `sweep_4621_text2.py`: take the first 3 pages of each file (`reader.pages[:3]`), extract them from both trees, join the three pages of text with `\x00` and take a sha1. Each file has a watchdog and is skipped on timeout; of the 3,791 files, 3,790 ran to completion, 117 of them raised the same extraction error on both sides, the rest were comparable, and 62 hashed differently.

The second review switched to the full-page basis: 3,788 files, 11,665 pages, text taken page by page and compared page by page; 110 pages differ, spread across 74 files. It is an independent implementation and does not share my script.

| Basis | Denominator | Unit | Differences |
| --- | --- | --- | --- |
| First 3 pages per file | 3,790 files | files | 62 |
| Full page | 3,788 files / 11,665 pages | pages | 110 (74 files) |

The two numbers do not answer the same question. **62 is the number of files where at least one page changed; 110 is how many pages changed.** Sampling the first 3 pages also misses any change from page 4 on. Setting 62 against 110 can only yield the wrong conclusion that someone miscounted.

Each unit has its own use: accepting a fix is a file-level question — which files behave differently; assessing risk is a page-level question — how many pages are affected in total. A file count alone makes the change look smaller than it is; a page count alone hides the blast radius.

The 3-page basis exists to screen files, not to quantify: it tells you which 62 files are worth opening; the full-page basis then counts pages. The reverse does not hold — the full-page basis does not tell you which files changed as a whole, it only gives pages.

## The number that actually matters

`chars_changed: 0`. Across the 110 pages, not one character changed; only line breaks and spaces.

The second script computes that number itself: strip the whitespace from both texts, then compare the character sequences. `abc` and `a b\nc` are identical under this basis — the separator is exactly what is in question, not the characters.

The 110 pages are under one percent of the 11,665.

That narrows the problem from "the text got corrupted" to "the separators changed": both the evidence that the fix works and the evidence of collateral damage can only be found at the separator level. Pages are classified by the shape of their difference: only more line breaks, only more spaces, both, or the reverse. The distribution of the 110:

| Change | Pages |
| --- | --- |
| More line breaks | 76 |
| More spaces | 17 |
| Mixed | 10 |
| Fewer line breaks | 5 |
| Fewer spaces | 2 |

In the sample I inspected, most are the fix: in `PDFBOX-1776-0` the 6-point text below the 计划表 header of a Chinese table starts a new line; in `PDFBOX-1818-0` the entries of a Spanish syllabus separate; in `PDFBOX-816-0` `Filing Status` and its content in a US tax form go on separate lines; in `PDFBOX-2806-0` the footnote `1 There was no 1999 evaluation...` breaks onto a new line; in `PDFBOX-894-1` `Índice` separates from the body; in `PDFBOX-2170-0` the maths `K+`, `K0`, `K-` had been split one character per line and the PR merges them into one line, which is more correct than main.

Collateral damage exists too, and it traces to a mechanism: page 5 of `PDFBOX-1288-12.pdf`, the `qz={` in the Bitcoin white paper — an 11-point `q`, a 6.6-point subscript `z`, moved down 2.3. main gives `qz={ 1 if p≤q`, the PR gives `q z={ 1 if p≤q`. In `PDFBOX-372-0.pdf` a leading `Add` becomes ` Add`, and in the garbled text of `PDFBOX-3874-0.pdf` and `PDFBOX-2715-0.pdf` extra spaces appear.

The cause is that changing font size swaps out the whole font state: the line-break threshold should use the new size, but `spacewidth` in the space test shrinks along with it (1.43 → 0.78), while `str_widths` still holds the width of the old text `q`. The two quantities should come from the same run of text.

The debug output shows that cell directly: `size=6.60 str_h=11.00 delta=-2.30 thr=5.28 spacew=0.78 widths=5.50`, where main has `spacew=1.43` at the same point. The threshold is lower, so a space gets inserted.

The PR touches only separators because `_post_process_text_operation` decides only whether to insert a space and whether to break the line; the characters themselves come from `Tj` and `TJ` in the content stream, and that path is unchanged. `chars_changed: 0` is not a coincidence; it follows from the scope of the change.

## The minimal fix only shows separability

Keep the space test bound to the old font size and let only the line-break threshold see the new one. Measured on the 110 pages: 71 keep the PR's output, 35 go back to main, 4 differ from both.

Note that `font_state._replace(font_size=self.font_size)` does not work: `font_size` feeds both the line-break threshold and the space width, so replacing that one field moves both at once.

My public comment stops at "separable": `spacewidth` and `str_widths` should share one font size, and that half can be changed on its own; how the threshold should be set is a different judgement and belongs to the author. Those 4 pages that differ from both show a third state, and I did not finish explaining them.

In the inline comment as posted, the last sentence is the one that matters:

> of the 110 corpus pages that differ from main, 71 keep this PR's output, 35 go back to main, 4 differ from both. I am not claiming that split is correct.

"I am not claiming that split is correct" is not politeness. 71 and 35 show only that the two quantities can be separated, not which side is right once they are apart; **a split that runs on the corpus is not the same as a correct split**.

The review also used 7.1.1 as a control: `heading19_5` is broken in 7.1.1 and the PR restores it; `heading19_5_no_tstar` is also glued in 7.1.1 and the PR breaks it — a change that goes beyond 7.1.1, in the same direction.

## Report three things with every difference count

Denominator, unit, sampling window. Leave one out and two numbers look contradictory while each is saying something else.

The 110 pages from the review do not refute 62; they expand "62 files" into "110 pages". To say how much a fix changed, both numbers are needed.
