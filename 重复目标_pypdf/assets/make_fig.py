"""Draw the two-index diagram for the pypdf #4733 note.

The figure contrasts the normal append path with clone_from() on a document
that still has the old catalog /Dests dictionary.  It is intentionally a
structure diagram, not a second rendering of the probe table.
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
W, H = 1400, 960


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

    text(60, 32, "合并后，第二份书签为什么指向第一份", 36, INK, bold=True)
    text(60, 88, "同一个 /section.1，读与写却查了不同的目标表。", 20, MUTED)
    text(1120, 42, "head 2ee5875", 16, MUTED, mono=True)

    # The two documents and the two places where a name can be stored.
    panel(60, 150, 665, 405, GREY_FILL)
    text(88, 172, "clone_from 的第一份文档", 23, INK, bold=True, max_right=635)
    panel(88, 215, 630, 285, WHITE)
    text(105, 230, "/Dests  /section.1 → page 0", 19, INK, mono=True, max_right=610)
    text(105, 260, "旧 catalog 字典", 17, MUTED, max_right=610)
    panel(88, 310, 630, 380, WHITE)
    text(105, 325, "写入端只检查这里", 20, INK, bold=True, max_right=610)
    text(105, 355, "/Names/Dests", 18, MUTED, mono=True, max_right=610)

    panel(715, 150, 1340, 405, WHITE)
    text(743, 172, "第二份文档（append）", 23, INK, bold=True, max_right=1310)
    panel(743, 215, 1310, 285, GREY_FILL)
    text(760, 230, "/Names/Dests  /section.1 → page 2", 18, INK, mono=True, max_right=1290)
    text(760, 260, "新 name tree", 17, MUTED, max_right=1290)
    text(743, 315, "链接里仍保存名字", 20, INK, bold=True, max_right=1310)
    text(743, 350, "/Dest = \"/section.1\"", 18, MUTED, mono=True, max_right=1310)

    # The actual code-level mismatch.
    panel(60, 435, 1340, 585, WHITE, RED)
    text(88, 455, "两条路径的分叉", 22, INK, bold=True, max_right=1310)
    text(88, 495, "reader: catalog /Dests  →  page 0", 18, RED, mono=True, max_right=650)
    text(715, 495, "writer: /Names/Dests only", 18, RED, mono=True, max_right=1310)
    text(88, 540, "读与写没有使用同一份索引", 20, INK, bold=True, max_right=1310)

    # Observed outcomes in the current head.
    panel(60, 620, 665, 835, GREEN_TINT, GREEN)
    text(88, 642, "普通 append：当前 head 重写链接", 22, GREEN, bold=True, max_right=635)
    text(88, 685, "raw = [page 5, /Fit]", 18, INK, mono=True, max_right=635)
    text(88, 725, "解析到第 5 页", 23, GREEN, bold=True, max_right=635)
    text(88, 770, "碰撞被发现，名字被替换", 18, MUTED, max_right=635)

    panel(715, 620, 1340, 835, RED_TINT, RED)
    text(743, 642, "clone_from + 旧 /Dests：仍指向第 0 页", 21, RED, bold=True, max_right=1310)
    text(743, 685, "raw = '/section.1'", 18, INK, mono=True, max_right=1310)
    text(743, 725, "应为第 5 页，实际为第 0 页", 22, RED, bold=True, max_right=1310)
    text(743, 770, "旧 /Dests 没有参与碰撞检查", 18, MUTED, max_right=1310)

    d.line([(60, 875), (1340, 875)], fill=LINE, width=2)
    segs.append((60, 875, 1340, 875))
    text(60, 895, "普通 append 与 clone_from 的实际落点。", 20, INK, max_right=1340)
    text(60, 930, "五组 base/head 对照见 probe_4733.py。", 18, MUTED, max_right=1340)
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

    out = HERE / "fig1_two_indexes.png"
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
