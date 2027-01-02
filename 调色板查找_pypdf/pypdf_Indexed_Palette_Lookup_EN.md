# pypdf 7.2.0's /Indexed images: hival 999 raises ValueError, and a CMYK base comes back as a 12,428 B TIFF

A 64×64 `/Indexed` image whose base is `/DeviceCMYK`, lookup table four colors of sixteen bytes. pypdf 7.1.1 reads it as `Im0.png`, 190 bytes; 7.2.0 reads it as `Im0.tif`, 12,428 bytes, uncompressed. Another `/Indexed` image, this one with a base pypdf does not recognize and `hival` written as 999, makes `page.images[0].name` raise `ValueError: illegal image mode` on 7.2.0; the same file is `Im0.png`, 68 bytes, on 7.1.1.

Both come from the security fix [#4532](https://github.com/py-pdf/pypdf/pull/4532), shipped in 7.2.0 (2026-11-26). Two follow-up fixes merged on November 30; as of December 1 the latest release is still 7.2.0, and stepping back to 7.1.1 (`pip install pypdf==7.1.1`) avoids both.

An `/Indexed` color space in a PDF is a one-line array: `base` is the color space underneath, `hival` is the largest index, then the lookup table:

```text
/ColorSpace [/Indexed /DeviceCMYK 3 <00000000 FF000000 80402010 000000FF>]
```

`hival` 3 means four entries, each four bytes (CMYK). The image that fails to read is the same array with the second element swapped for a name pypdf does not know, and `hival` written as 999. A file whose base is itself an `/Indexed` looks like this:

```text
/ColorSpace [/Indexed [/Indexed /DeviceRGB 1 <000000FFFFFF>] 999 <00FF>]
```

The inner array gives two RGB colors; the outer one claims a thousand indices.

## #4532 moved the code and added a cap

The 7.2.0 release notes list #4532 under Security: Limit size of indexed color space lookup tables. The table's length is computed from the file's `hival`, and `hival` is an integer the file supplies; capping it at 255 (the comment cites ISO 32000-2, 8.6.6.3) stops a file claiming `hival` 999 from demanding a thousand entries. The same change moved seventy-odd lines of inline palette handling out of `_handle_flate()` into a new function, `__handle_flate__valid_mode()`:

```python
is_hival_limited = isinstance(hival, (int, float)) and hival > 255
if is_hival_limited:
    hival = 255
```

The table must be exactly `(hival + 1) * nb` bytes, where `nb` is the number of bytes per color value in the base. During the move, that formula got used twice: once to truncate, once to check. #4532's own tests cover the case where `hival` is over the limit and the base is valid, and nothing else.

## 0 != 0

The entry point for reading images is `page.images`, which hands each image XObject to `_xobj_to_image()`; that computes the mode, filter and color space, and `/FlateDecode` streams go to `_handle_flate()`. Both breaks sit between `_handle_flate()` and the new function it calls.

`nb` comes from a table lookup keyed by the base's mode:

```python
nb, conv, mode = {
    "1": (0, "", ""),
    "L": (1, "P", "L"),
    "P": (0, "", ""),
    "RGB": (3, "P", "RGB"),
    "CMYK": (4, "P", "CMYK"),
}[_get_image_mode(base, 0, "")[0]]
```

When the base is a name pypdf does not recognize, `_get_image_mode`'s name table has no entry for it and falls back to indexing by component count, with `mode_values` being `["1", "L", "P", "RGB", "CMYK", "2bits", "4bits"]`. **The same base is asked for its component count twice, and the two answers differ**: computing the image mode (`_get_mode_and_invert_color`, which passes 2 for a monochrome image paired with a color space that is not Gray) lands on `mode_values[2]`, which is `P`; computing `nb` asks for zero components and lands on `mode_values[0]`, which is `1`. Both rows give `nb` 0 in the table above. When the base is itself an `/Indexed`, the result is the same.

![The same base asked twice: the image mode takes 2 components and lands on P, nb takes 0 and lands on 1; either way nb is 0, hival plus one times zero truncates to an empty table, 0 != 0 passes the check, and putpalette raises on an image already converted to RGB](assets/indexed-lookup.png)

So after `hival` is clamped to 255, the truncation line cuts the table down to nothing, and the check right after it uses the same product, which goes to zero too:

```python
lookup = lookup[: (hival + 1) * nb]    # hival is 255 now, nb is 0, the slice length is 0
if len(lookup) != (hival + 1) * nb:    # 0 != 0, the check passes
    logger_warning("Invalid Lookup Table in %(obj_as_text)s", source=__name__, obj_as_text=obj_as_text)
    lookup = None
```

An empty byte string is accepted as a valid palette. Before `putpalette()` is reached, `_convert_image(image=img, mode=conv)` has already turned the P-mode image into RGB (`conv` is the empty string too, and Pillow's `convert("")` gives RGB), and an RGB image cannot take a palette:

```text
ValueError: illegal image mode
```

An empty palette on a P-mode image raises nothing by itself — the failure is that the image changed mode before the palette went on. 7.1.1 has no truncation step, so the same file reaches `len(2) != (999 + 1) * 0`, `2 != 0` is true, and the table is dropped after a warning; the image reads fine, just without that table. **Truncation and the check share one product, and when the product is zero both sides go to zero, leaving the check with nothing to check.**

The empty-lookup case fails on 7.1.1 as well: `hival` 1, a zero-byte table, `0 != 0` is false again, and it reaches `putpalette()` the same way. That is a pre-existing error, not something 7.2.0 brought. In #4558's description, 2-bit and 4-bit `/Indexed` images take this path too: `_expand_low_bit_samples()` expands them into P-mode images first, and they land on the same empty palette.

## The image is RGB; the container is still CMYK

The other half of the same refactor is in the return value. `__handle_flate__valid_mode()` converts the CMYK palette to RGB by hand, writes it into the image, and returns the converted image:

```python
return _convert_image(image=img, mode="L" if base == ColorSpaces.DEVICE_GRAY else "RGB")
```

`mode` stays inside the function. The outer `_handle_flate()` still picks the container from its own `mode`: `if mode == "CMYK":` sets `image_format = "TIFF"` and `extension = ".tif"`. The pixels are RGB and the filename and container follow CMYK: a 190-byte PNG becomes a 12,428-byte uncompressed TIFF — 64 × 64 pixels at three bytes each is 12,288, plus 140 bytes of TIFF header and tags. On 7.1.1 this code was inline, and `mode = "RGB"` assigned to `_handle_flate()`'s own local, so the output was a PNG.

## Two fixes, two separate wounds

Two fixes merged on November 30: #4550 at 12:05 UTC, handing out the return value together with `mode`; #4558 at 12:40 UTC, changing the guard on `nb`. 7.2.0 was released November 26, four days earlier. The merge commit of #4558 has the merge commit of #4550, `13df9dd`, as its parent, so both fixes can be stacked on one tree and compared cell by cell.

The demo's third column has only the first fix: the CMYK cell is back to a 190-byte PNG, and the other three still raise on the empty palette. The fourth column has both, and all five cells pass.

| case | 7.1.1 | 7.2.0 | after #4550 | after #4558 |
| --- | --- | --- | --- | --- |
| unrecognized base, hival 999 | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| base is another `/Indexed`, hival 999 | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| empty lookup table, hival 1 | `ValueError` | `ValueError` | `ValueError` | PNG 68 B |
| `/DeviceCMYK` base, 64×64 | PNG 190 B | TIFF 12,428 B | PNG 190 B | PNG 190 B |
| `/DeviceRGB` base, valid table | PNG 71 B | PNG 71 B | PNG 71 B | PNG 71 B |

The images in the first three rows are 2×1 and compress to a few dozen bytes; the size difference only shows on the 64×64 image in the fourth row.

## The fix

\#4558 changes only the guard's condition:

```python
-    if img.mode == "1" and nb == 0:
+    if nb == 0:
```

The old comment says a two-color lookup table needs at least one byte per color, but the base resolved to a 1-bit or palette image. The guard only caught `mode 1`, and P-mode images and unrecognized bases also leave `nb` at 0, with nothing to catch them. Testing `nb` alone sends every mode down the warning path and skips `putpalette` — a zero-width lookup table cannot be applied to any image mode anyway. Reading the same file after the fix, the log reads:

```text
Cannot apply lookup for base /SomethingUnknown to image with mode P. Please share PDF with pypdf dev team
```

The image comes out. The signal that matches on 7.2.0 is the other line: the log first reports `hival 999 of /Indexed color space exceeds the maximum of 255 ... Ignoring additional lookup entries`, then the `ValueError` follows.

\#4550 brings `mode` out of the function:

```python
return _convert_image(image=img, mode="L" if base == ColorSpaces.DEVICE_GRAY else "RGB"), mode
```

`_handle_flate()` takes it and uses that `mode` to choose `image_format` and `extension`. Invalid lookup tables, 1-bit images and unrecognized bases keep their original mode and container.

Both fixes touch only `pypdf/generic/_image_xobject.py`, 11 lines added and 6 removed together, the rest tests. #4558 adds two regression tests asserting that an unknown base and an empty lookup table each leave only a warning and the image still reads. Before 7.2.0 the `/Indexed` handling was inline, and the move replaced "assign to a local" with "return a value"; both breaks sit on that boundary.

## Self-check

If reading an image from a PDF in hand raises this error, look for `hival ... exceeds the maximum of 255` in the log — if it is there, the file carries an out-of-range `/Indexed`. Try page by page:

```text
python -c "import pypdf;print([p.images[0].name for p in pypdf.PdfReader('in.pdf').pages])"
```

On 7.2.0 this raises `ValueError` on the first such image; on 7.1.1 it reads, with that palette dropped and the colors rendered without it. Valid files with `hival` at or below 255 are unaffected: no truncation, and the length check behaves as before.

## Reproduction

The project is in `调色板查找_pypdf/调色板查找_demo/`; `python -B run.py --test` takes about 2 seconds: five PDFs, each built and read back against four pinned commits (Windows, Python 3.12.14, Pillow 12.3.0). Each of the four snapshots carries only the 60 files of the `pypdf/` package, and `probe.py` puts the vendor path on `sys.path`, so whether pypdf is installed locally does not affect the conclusion.

All five PDFs are written by the library itself: `PdfWriter` creates the page, `DecodedStreamObject` adds a `/FlateDecode` image XObject. Reading goes through `page.images[0].name`, the same entry a user gets; the `ValueError` cells are the exception type raised on accessing `.name`, with the full message `ValueError: illegal image mode`.

Upstream: `py-pdf/pypdf`, [#4550](https://github.com/py-pdf/pypdf/pull/4550) and [#4558](https://github.com/py-pdf/pypdf/pull/4558), parent commit [13df9dd2](https://github.com/py-pdf/pypdf/commit/13df9dd2d302399662c00d0c87eed9f5b7b7f742), merge commit [075b6ed2](https://github.com/py-pdf/pypdf/commit/075b6ed22591ad4ea7f12a5dbf6ff5f25de135ef).
