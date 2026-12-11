# The error became a wrong image: pypdf expanded the data, not the image path

An 8×8 JPEG whose `/Filter` is written as the abbreviation `/DCT` throws `DeprecationError` on main the moment it is opened; [#4622](https://github.com/py-pdf/pypdf/pull/4622) makes it readable. The image pulled out of it is a 218 B PNG whose first pixel is (255, 216, 255). The same JPEG bytes with `/Filter` spelled out as `/DCTDecode` give a 632 B JPEG and (10, 20, 30).

My first pass through this PR concluded "no confirmed defect".

## What the first pass checked

Abbreviations like `/DCT` are allowed only inside inline images, per Table 92 of ISO 32000-2; on an ordinary stream the spelling is non-conforming. Since 7.0, pypdf has thrown `DeprecationError` on that spelling every time, and the point of #4622 is to read such files under `strict=False`: it puts an `_accept_filter_abbreviations` flag on the stream and maps the abbreviations in `/Filter` to full names before the data is read.

Files like this are not made up. The `issue10175.pdf` the PR cites comes from pdf.js's test corpus: 6.x reads it, and it broke once 7.0 started rejecting abbreviations. That round of changes was discussed in #4371, where the maintainers set the line: the public `decode_stream_data()` keeps rejecting abbreviations, and the mapping happens only on the read path.

I worked down that list:

- All seven abbreviations (`/Fl`, `/A85`, `/AHx`, `/LZW`, `/RL`, `/CCF`, `/DCT`) decode, and the mapping table matches `FilterTypeAbbreviations` one for one, no more, no less. Table 92 of 32000-2 lists exactly those seven; `/Br` is not in the table — the comment on `BrotliDecode` in `constants.py` says `abbreviation: Br`, which is a pre-existing issue unrelated to this PR.
- Xref streams and object streams came along for free: replace the `/Filter` of the `/Type /XRef` section in `resources/bytes.pdf` with an equal-length `/Fl` and main fails with `PdfReadError: Trailer cannot be read`, while the PR tree opens the file and extracts text. The author named xref streams in #4371, but the PR has no test for them.
- The edges went back down their old paths: empty streams, `/Filter null`, a `/Filter` that is not an array, an array holding an indirect reference, more filters than `stream_filters_maximum_length` — each either ends with the same result as main or keeps the original `LimitReachedError`.
- I looked at how the flag propagates, too: clone, replicate and `flate_encode` each copy `_accept_filter_abbreviations` once, so the write path does not suddenly throw again.
- `ruff check .` and `mypy pypdf` are clean, and all three tests selected by `test_filters.py -k abbreviation` pass.

None of that was wrong. What was wrong is that I took "it decodes" as the whole of that path.

## Decoding is only the first path

The patch changes `EncodedStreamObject.get_data()` (`pypdf/generic/_data_structures.py:1463`):

```python
source = _expand_filter_abbreviations(self) if self._accept_filter_abbreviations else self
decoded.set_data(decode_stream_data(source))
```

It guarantees that the dictionary handed to `decode_stream_data()` holds no abbreviation. The image path reads the object's own dictionary, not the decoded data. `pypdf/generic/_image_xobject.py:900`:

```python
filters = x_object.get(StreamAttributes.FILTER, NullObject()).get_object()
last_filter = filters[-1] if filters and isinstance(filters, list) else filters
```

`last_filter` holds `/DCT`. The long chain of branches below matches full names — `/DCTDecode` (line 939), `/FlateDecode` (line 913) — and none of them matches `/DCT`, so it falls to the `else` at line 979, which exists for images with no filter and lays the data out pixel by pixel as raw samples.

DCTDecode does not decode in pypdf; the JPEG bytes are handed out as they are. So the three bytes `FF D8 FF` became the RGB components of the first pixel. The 218 B, the 255/216/255 — that is where they come from. `_apply_decode` (line 990) takes the same `last_filter`, so colour inversion and the like never ran either.

The image chain is "take the bytes first, then decide how to interpret them": `page.images` hands the XObject to `_xobj_to_image()`, which calls `get_data()` for the decoded bytes and then picks an interpretation by `last_filter`. Expanding the abbreviation changed the first half only. The second half still dispatches on the name in the dictionary, and the dictionary was never touched — the patch uses a shallow copy on purpose, so the original object keeps its `/Filter`. The data layer and the interpretation layer see two different dictionaries, and that is the break.

The shallow copy is not the mistake: on write-back the original `/Fl` must not be changed behind the author's back, or "just reading it" would alter the file's bytes. The problem is not the copy but that only `decode_stream_data()` was given it, not the code that picks the branch afterwards.

`/Fl` with `/Indexed` is the same thing in another shape: `/Fl` never enters the FlateDecode branch, the index bytes are taken as samples, and what comes out is a `P`-mode image with indices 0/1; only the full name `/FlateDecode` restores `(255, 0, 0)` and `(0, 255, 0)` from the palette.

| Input | main | #4622 |
| --- | --- | --- |
| `/DCT`, 8×8 JPEG | `DeprecationError` | 218 B PNG, pixel (255, 216, 255) |
| `/DCTDecode`, same bytes | 632 B JPEG, (10, 20, 30) | same |
| `/Fl`, `/Indexed`, two colours | `DeprecationError` | `P` mode, indices 0/1 |
| `/FlateDecode`, same palette | RGB (255, 0, 0) / (0, 255, 0) | same |

Two commands reproduce it, one per tree:

```powershell
$env:PYTHONPATH='E:\Open-sourse\pypdf\wt\main-clean'; python probe_4622_dct_data.py
$env:PYTHONPATH='E:\Open-sourse\pypdf\wt\4622';       python probe_4622_dct_data.py
```

base prints `DCT DeprecationError The filter name /DCT is deprecated and has been removed in pypdf 7.0.0`; head prints `DCT name: Im1.png data head: b'\x89PNG\r\n\x1a\n' len: 218 pixel: (255, 216, 255)`. The script is thirty-odd lines: build a one-page PDF, pull `page.images[0]`, print the name, the first eight bytes, the length and the first pixel. The `/DCTDecode` control runs in the same loop, one string away.

## How far the comment went

The input is non-conforming, and that is a fact — but it is also the reason the PR exists. Tolerating exactly these files is the point, and an image is a stream too. What had to be said is not "the file is invalid, so never mind", but that "**half of the read paths for the files you mean to tolerate were not updated**".

The other half has to be kept apart: `/Fl` on an `/Indexed` image already went wrong in 6.x, while `/DCT` is a new debt from 7.0 rejecting abbreviations. Run the two together and the PR reads as a regression, which does not hold.

Write-back is a separate matter. The author deliberately keeps the original `/Fl` bytes, and what `PdfWriter` produces still carries the non-conforming `/Filter`. Tolerate on read, leave it as it is on write — two things kept apart, and I raised nothing about this.

So the comment that went out said three things only: the image path reads the unexpanded dictionary; the byte counts and pixels of the two controls; and a suggestion to run `last_filter` and `lfilters` through the same mapping table. I did not ask for a rewrite, and said nothing about refactoring.

The comment sits on the mapping table added in `filters.py`, anchored to an added line of the diff. The PR was still open when I posted it; the author did not reply again, and there is one eyes reaction.

## How many read paths a field has

The second pass started with a search: grep the repository for `StreamAttributes.FILTER` and see where it is read. Besides `get_data()`, other places read it too — the image path is one. That search is more reliable than reading the diff: a diff shows what changed, not what did not.

`/Filter` passes through four places in this patch: `get_data()` uses it to decide whether to expand, `decode_stream_data()` decodes the expanded result, `_xobj_to_image()` picks a branch with it, and `_apply_decode()` takes the same `last_filter` to decide whether to invert the colours. The first two changed; the last two did not move.

When tolerating an input, list every function that reads the same field first, then decide which of them to change. The list is short, and **miss one and "it reads" becomes "it reads wrong"**.

The second pass changed one habit: stop comparing "did it throw" and compare the output itself. Run `/DCT` and `/DCTDecode` once each, compare the byte counts, compare the first pixel. **The missing exception is the PR's intent; whether the pixels are right is the result**.

The first pass did all its homework on the decoding path, so its conclusion covered only that path.
