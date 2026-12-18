"""重绘《ConvertTo-Json 默认深度》一文的配图。

fig1_depth_cutoff.png：默认 -Depth 2 下深度怎么数（根不占、每层对象值占一层、
标量不占、嵌套数组占一层），第三层对象被换成字符串的位置；右侧给出 -Depth 2
与 -Depth 3+ 的两种输出、两类对象的截断字符串形态。

图只承载「截断发生在哪一层、换成了什么」的结构；cmdlet 输出与版本差别留给正文表格。
依据：本机实测（probe-jsondepth.ps1，见 .yan/JSON深度_powershell/记录.md）。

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
    text(60, 28, "ConvertTo-Json 默认 -Depth 2：第三层起的对象被换成字符串", 30, INK, bold=True)
    text(60, 82, "根对象本身不占深度；往下每层对象值占一层；标量不占深度；嵌套数组占一层。", 17, MUTED)

    # ---- 左侧：嵌套结构 ----
    panel(60, 130, 640, 340, WHITE)
    text(80, 144, "根对象 · 不占深度", 15, MUTED)
    panel(100, 180, 560, 270, WHITE)
    text(120, 194, "第 1 层 · a 的值", 15, MUTED)
    panel(140, 236, 480, 194, WHITE)
    text(160, 250, "第 2 层 · b 的值", 15, MUTED)
    panel(180, 292, 400, 118, RED_TINT)
    text(380, 330, '"c": "@{d=1}"', 22, RED, mono=True, anchor="mm")
    text(380, 372, "第三层对象 · 超出深度 2 → 换成字符串", 14, RED, anchor="mm")

    # ---- 右侧：两种输出与截断形态 ----
    text(760, 140, "-Depth 2（默认）：", 17, INK, bold=True)
    text(760, 172, '"c": "@{d=1}"', 20, RED, mono=True)
    text(760, 205, "该是对象的地方是个字符串；5.1 连警告都没有", 14, MUTED)
    text(760, 250, "-Depth 3 起：", 17, INK, bold=True)
    text(760, 282, '"c": { "d": 1 }', 20, GREEN, mono=True)
    text(760, 315, "完整序列化；往返后 back.a.b.c.d = 1", 14, MUTED)
    text(760, 360, "截断处的字符串形态：", 17, INK, bold=True)
    text(760, 392, 'pscustomobject → "@{d=1}"', 16, INK, mono=True)
    text(760, 418, 'hashtable → "System.Collections.Hashtable"', 16, INK, mono=True)
    text(760, 446, "正是两类对象各自字符串插值的结果", 14, MUTED)

    # ---- 底部判据 ----
    d.rectangle([60, 512, 1340, 514], fill=LINE)
    segs.append((60, 513, 1340, 513))
    text(60, 530, "判据：-Depth 默认 2，第三层起的对象变成字符串；给 -Depth 留足余量，5.1 上别指望警告——自己验关键字段。", 18, INK)
    text(60, 566, "警告文案说「截断」，实际行为是字符串替换——#13692 在 7.1 加上这条警告。", 14, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_depth_cutoff.png"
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