"""Draw the three-rdf:Description diagram for the pypdf #4769 note.

Left: the three Description elements of PDFBOX-4753-0.pdf and the read path.
Right: the old setter path (cleans only the first Description) and the
head path (_remove_property cleans every matching Description).
Run from this directory with: python make_fig.py
"""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = Path(os.environ.get("CJK_FONT", "C:/Windows/Fonts/msyh.ttc"))
FONT_BOLD = Path(os.environ.get("CJK_FONT_BOLD", "C:/Windows/Fonts/msyhbd.ttc"))
MONO = Path(os.environ.get("MONO_FONT", "C:/Windows/Fonts/consola.ttf"))
if not FONT.exists():
    raise SystemExit("Set CJK_FONT to a CJK font (e.g. Noto Sans CJK).")
if not FONT_BOLD.exists():
    FONT_BOLD = FONT
if not MONO.exists():
    raise SystemExit("Set MONO_FONT to a monospace font.")

INK, MUTED, LINE = "#202c33", "#59676e", "#d4dbda"
RED, RED_TINT = "#ad5144", "#f2e4e0"
GREEN, GREEN_TINT = "#3d7a63", "#e2ede7"
GREY_FILL = "#eceeea"
BG, WHITE = "#f6f5f0", "#ffffff"
W, H = 1400, 940


def draw(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []
    segs: list[tuple[float, float, float, float]] = []

    def font_for(size, bold=False, mono=False):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        return ImageFont.truetype(str(path), size)

    def text(x, y, value, size=22, color=INK, bold=False, mono=False,
             anchor="lt", max_right=None):
        font = font_for(size, bold, mono)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, ("canvas-x", value, box)
        assert box[1] >= 0 and box[3] <= H, ("canvas-y", value, box)
        if max_right is not None:
            assert box[2] <= max_right, ("cell-overflow", value, box, max_right)
        if with_text:
            for previous, previous_box in boxes:
                overlap = (min(box[2], previous_box[2]) > max(box[0], previous_box[0])
                           and min(box[3], previous_box[3]) > max(box[1], previous_box[1]))
                assert not overlap, ("text-overlap", value, previous)
            boxes.append((value, box))
            d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def panel(x0, y0, x1, y1, fill=WHITE, bar=None):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        if bar:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)
        segs.extend([(x0, y0, x1, y0), (x1, y0, x1, y1),
                     (x1, y1, x0, y1), (x0, y1, x0, y0)])

    text(60, 32, "XMP 的属性住在第三份 rdf:Description 上", 36, INK, bold=True)
    text(60, 86, "读端扫过每一份 Description；旧的 setter 只清第一份，旧值会把新值盖回去。", 20, MUTED)
    text(1100, 40, "pypdf #4769 · head a9fc8b01", 16, MUTED, mono=True)

    # Left: the three Description elements of PDFBOX-4753-0.pdf.
    panel(60, 150, 690, 610, WHITE)
    text(88, 170, "PDFBOX-4753-0.pdf 的三份 rdf:Description", 22, INK, bold=True, max_right=660)
    panel(88, 215, 660, 285, GREY_FILL)
    text(105, 226, "第 1 份   pdf:* 属性", 19, INK, mono=False, max_right=640)
    text(105, 256, "pdf:Producer / pdf:Title / pdf:Author …", 17, MUTED, max_right=640)
    panel(88, 300, 660, 370, GREY_FILL)
    text(105, 311, "第 2 份   xap:* 属性 + xap:Title 子元素", 19, INK, max_right=640)
    text(105, 341, "xap:CreateDate / xap:MetadataDate …", 17, MUTED, max_right=640)
    panel(88, 385, 660, 495, WHITE, RED)
    text(105, 396, "第 3 份   dc:* 属性（xmlns:dc 只在这里声明）", 18, INK, max_right=640)
    text(105, 426, "dc:creator='DPV/AM'", 17, RED, mono=True, max_right=640)
    text(105, 452, "dc:title='Algemeen ambtsbericht Angola'", 17, RED, mono=True, max_right=640)
    text(105, 476, "dc:description='oktober 2003'", 17, RED, mono=True, max_right=640)
    text(88, 520, "读：get_element() 对每份先看属性、再看子元素", 19, INK, max_right=660)
    text(88, 552, "     拿到的值来自第 3 份；第 1 份是", 18, MUTED, max_right=660)
    text(88, 578, "     _get_or_create_description() 的返回值", 18, MUTED, mono=True, max_right=660)

    # Right top: old head.
    panel(730, 150, 1340, 480, RED_TINT, RED)
    text(758, 170, "旧 head 2fb51886：setter 只清第 1 份", 21, RED, bold=True, max_right=1310)
    text(758, 212, "dc_title = NEW TITLE  →  挂到第 1 份", 18, INK, max_right=1310)
    text(758, 244, "第 3 份的旧属性没有动", 18, INK, max_right=1310)
    text(758, 292, "再读 dc_title   → Algemeen ambtsbericht Angola", 18, RED, bold=True, max_right=1310)
    text(758, 326, "再读 dc_creator → ['NEW CREATOR', 'DPV/AM']", 18, RED, bold=True, max_right=1310)
    text(758, 368, "dc_title 按语言键覆写：文档顺序里后到的旧属性把新值盖回去", 17, MUTED, max_right=1310)
    text(758, 402, "dc_creator 按列表追加：新值在前，旧值排在后", 17, MUTED, max_right=1310)
    text(758, 440, "14 / 250 份带 dc:* 属性的语料文件都是这个结果", 17, MUTED, max_right=1310)

    # Right bottom: head.
    panel(730, 500, 1340, 830, GREEN_TINT, GREEN)
    text(758, 520, "head a9fc8b01：_remove_property() 清全部匹配", 21, GREEN, bold=True, max_right=1310)
    text(758, 562, "遍历 rdf:about 相同的每一份 Description", 18, INK, max_right=1310)
    text(758, 594, "删同名直接子元素 + removeAttributeNode()", 18, INK, max_right=1310)
    text(758, 642, "再读 dc_title   → NEW TITLE", 18, GREEN, bold=True, max_right=1310)
    text(758, 676, "再读 dc_creator → ['NEW CREATOR']", 18, GREEN, bold=True, max_right=1310)
    text(758, 718, "测试放了 4 份：三份 about=\"\" 加一份 about=\"urn:other\"", 17, MUTED, max_right=1310)
    text(758, 750, "urn:other 的 dc:creator 保留；清空后三项读空", 17, MUTED, max_right=1310)
    text(758, 786, "14 份真实文件设新值后旧值残留：14 → 0", 17, MUTED, max_right=1310)

    d.line([(60, 855), (1340, 855)], fill=LINE, width=2)
    segs.append((60, 855, 1340, 855))
    text(60, 875, "合成两段 XMP 的三棵树读数见正文表；这里画的是 3 份 Description 的布局与两条 setter 路径。", 20, INK, max_right=1340)
    text(60, 910, "探针：XMP属性_pypdf/probe_4769_xmp.py", 18, MUTED, max_right=1340)
    return im, boxes, segs


def main() -> Path:
    im, boxes, segs = draw(with_text=True)
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4
                   and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_three_descriptions.png"
    im.save(out)

    plain, _, _ = draw(with_text=False)
    px = plain.load()
    worst = 0
    for value, (b0, b1, b2, b3) in boxes:
        dark = 0
        for yy in range(max(0, int(b1)), min(H, int(b3) + 1)):
            for xx in range(max(0, int(b0)), min(W, int(b2) + 1)):
                r, g, bl = px[xx, yy][:3]
                if 0.299 * r + 0.587 * g + 0.114 * bl < 140:
                    dark += 1
        worst = max(worst, dark)
        assert dark == 0, ("text-box-has-ink-without-text", value, dark)
    print(out, "text-boxes:", len(boxes), "max-dark-without-text:", worst)
    return out


if __name__ == "__main__":
    main()
