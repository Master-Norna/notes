"""重绘《PowerShell 路径通配符》一文的配图。

fig1_pattern_match.png：模式 v1.0[beta] 的匹配拆解——字面量 v1.0 + 字符类
[beta]（匹配恰好一个字符）。真目录后面是六个字符，匹配不上；诱饵 v1.0b 命中。
场景 A（无诱饵）工具报「不存在」；场景 B（有诱饵）读、进、删落到诱饵身上。

图只承载「模式怎么匹配、谁命中谁落空」的结构；cmdlet 逐项行为留给正文表格。
依据：本机实测（probe-pswild.ps1 场景 A/B、E3，见 .yan/通配符路径_powershell/记录.md）。

在本目录运行：python make_fig.py
设 CJK_FONT / CJK_FONT_BOLD / MONO_FONT 可覆盖字体路径。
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

W, H = 1400, 620

boxes: list[tuple[str, tuple]] = []
segs: list[tuple[float, float, float, float]] = []


def draw(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    def font_for(size, bold, mono):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        return ImageFont.truetype(str(path), size)

    def text(x, y, value, size=24, color=INK, bold=False, mono=False, anchor="lt", max_right=None):
        font = font_for(size, bold, mono)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, ("canvas-x", value, box)
        assert box[1] >= 0 and box[3] <= H, ("canvas-y", value, box)
        if max_right is not None:
            assert box[2] <= max_right, ("cell-overflow", value, box, max_right)
        if with_text:
            for prev, pbox in boxes:
                overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                           and min(box[3], pbox[3]) > max(box[1], pbox[1]))
                assert not overlap, ("text-overlap", value, prev)
            boxes.append((value, box))
            d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def panel(x, y, w, h, fill):
        d.rectangle([x, y, x + w, y + h], fill=fill, outline=LINE)
        segs.append((x, y, x + w, y))
        segs.append((x + w, y, x + w, y + h))
        segs.append((x + w, y + h, x, y + h))
        segs.append((x, y + h, x, y))

    # ---- 抬头 ----
    text(60, 28, "模式 v1.0[beta] 只匹配「v1.0 + 一个字符」，不匹配名叫 v1.0[beta] 的目录", 30, INK, bold=True)
    text(60, 82, "-Path 把它拆成两段：字面量 + 字符类；字符类匹配恰好一个字符，取自集合 b、e、t、a。", 17, MUTED)

    # ---- 模式拆解 ----
    text(60, 146, "模式", 22, MUTED, bold=True)
    panel(180, 130, 170, 56, GREY_FILL)
    panel(350, 130, 170, 56, RED_TINT)
    text(265, 158, "v1.0", 24, INK, mono=True, anchor="mm")
    text(435, 158, "[beta]", 24, RED, mono=True, anchor="mm")
    text(265, 198, "字面量：原样匹配", 14, MUTED, anchor="mt")
    text(352, 198, "字符类：匹配恰好一个字符（b、e、t、a）", 14, RED, anchor="lt")

    # ---- 真目录：匹配不上 ----
    text(60, 252, "真目录", 22, INK, bold=True)
    panel(180, 246, 340, 56, WHITE)
    text(350, 274, "v1.0[beta]", 24, INK, mono=True, anchor="mm")
    text(560, 252, "匹配不上", 22, RED, bold=True)
    text(560, 288, "v1.0 后面是六个字符，模式只收一个", 15, MUTED)
    text(850, 254, "场景 A：模式谁都匹配不上", 17, INK)
    text(850, 288, "Test-Path 报「不存在」，Get-ChildItem 静默 0 项", 15, MUTED)

    # ---- 诱饵目录：命中 ----
    text(60, 392, "诱饵目录", 22, INK, bold=True)
    panel(180, 386, 340, 56, WHITE)
    b1 = text(204, 414, "v1.0", 24, INK, mono=True, anchor="lm")
    text(b1[2], 414, "b", 24, GREEN, bold=True, mono=True, anchor="lm")
    text(560, 392, "命中", 22, GREEN, bold=True)
    text(560, 428, "b 在集合 {b, e, t, a} 里", 15, MUTED)
    text(850, 394, "场景 B：模式命中诱饵", 17, INK)
    text(850, 428, "读、进、删全落到诱饵身上，Remove-Item 无声删掉它", 15, MUTED)

    # ---- 底部判据 ----
    d.rectangle([60, 512, 1340, 514], fill=LINE)
    segs.append((60, 513, 1340, 513))
    text(60, 530, "判据：模式匹配不上，工具报「不存在」；匹配到诱饵，就作用到诱饵身上——两种下场都比报错更危险。", 18, INK)
    text(60, 566, "不是自己起的路径，用 -LiteralPath：没有字符会被解释成通配符，两壳行为一致。", 14, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_pattern_match.png"
    im.save(out)

    plain = draw(with_text=False)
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