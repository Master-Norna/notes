"""重绘《ConvertFrom-Json 的数字》一文的配图。

fig1_hidden_tail.png：同一段金额脚本在两个壳里的对照——打印输出一模一样
（都是 0.3），真值与 -eq 比较一个精确一个带尾巴。图只承载「差别藏在真值里、
打印看不出来」这一点；类型矩阵留给正文表格。
依据：本机实测（probe-jsonarith.ps1 / probe-jsonint.ps1，
见 .yan/素材探查_20261218/记录.md）。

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

W, H = 1400, 610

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
    text(60, 28, "同一份 JSON、同一段脚本：打印都是 0.3，比较一个 True 一个 False", 30, INK, bold=True)
    text(60, 80, "差别藏在真值里：默认格式化把 Double 的尾巴舍掉了，打印看不出来，一比较才显形。", 16, MUTED)

    # ---- 代码带 ----
    panel(60, 118, 1280, 72, WHITE)
    text(84, 142, '$o = \'{"price": 0.1, "qty": 3}\' | ConvertFrom-Json      $total = $o.price * $o.qty', 17, INK, mono=True)

    # ---- 两壳列头 ----
    text(84, 222, "Windows PowerShell 5.1", 20, INK, bold=True)
    text(744, 222, "PowerShell 7", 20, INK, bold=True)
    segs.append((700, 214, 700, 424))

    LX, RX = 344, 1004

    def row(y, label, lval, lcolor, rval, rcolor, lbold=False, rbold=False):
        text(84, y, label, 17, MUTED)
        text(LX, y - 2, lval, 18, lcolor, bold=lbold, mono=True)
        text(RX, y - 2, rval, 18, rcolor, bold=rbold, mono=True)

    row(262, "类型", "Decimal", INK, "Double", INK)
    row(306, "真值", "0.3", GREEN, "0.30000000000000004", RED)
    # 打印行：两壳同值，加底色强调「一模一样」
    d.rectangle([LX - 10, 344, LX + 58, 380], fill=GREY_FILL)
    d.rectangle([RX - 10, 344, RX + 58, 380], fill=GREY_FILL)
    text(84, 350, "打印 $total", 17, MUTED)
    text(LX, 348, "0.3", 18, INK, mono=True)
    text(RX, 348, "0.3", 18, INK, mono=True)
    row(394, "比较 -eq 0.3", "True", GREEN, "False", RED, lbold=True, rbold=True)

    text(84, 440, "打印输出两壳一模一样——默认格式化把尾巴舍掉了；差别只在拿 -eq 比、求和后校验时才显形。", 15, MUTED)

    # ---- 底部判据 ----
    d.rectangle([60, 486, 1340, 488], fill=LINE)
    segs.append((60, 487, 1340, 487))
    text(60, 506, "判据：打印看着对 ≠ 算得对。金额从 5.1 迁 7，先 cast 成 [decimal] 再算，别让解析器默认替你选。", 18, INK)
    text(60, 544, "类型差别来自 ConvertFrom-Json 的解析默认：5.1 对不带指数的十进制用 Decimal，7 一律 Double；完整类型矩阵见正文。", 14, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_hidden_tail.png"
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