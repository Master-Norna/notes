"""重绘《Python csv 模块：不写 newline=''》一文的配图。

fig1_byte_layers.png：写侧两层叠加（csv 写 \r\n、Windows 文本层把 \n 再翻成
\r\n、落盘成 \r\r\n）与读侧翻倍（csv.reader 读回 6 行、DictReader/pandas 吞成
2 行），下方 Linux 对照（os.linesep=\n 不翻译、字节相同）。图只承载「多出来的
\r 是哪一层叠出来的、读回为什么翻倍」；字节样本与修法留给正文。
依据：本机实测（probe-csv.py / probe-csv-pandas.py，两平台，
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
BG, WHITE = "#f6f5f0", "#ffffff"

W, H = 1400, 770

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

    def arrow(x0, x1, y):
        d.line((x0, y, x1 - 10, y), fill=MUTED, width=3)
        d.polygon([(x1, y), (x1 - 12, y - 7), (x1 - 12, y + 7)], fill=MUTED)
        segs.append((x0, y, x1 - 10, y))

    def centered_pair(cx, y, cjk_part, mono_part, color, size):
        # Consolas 没有 CJK 字形：中文用正文字体、字节用等宽，拼起来居中
        w1 = d.textlength(cjk_part, font=font_for(size, False, False))
        w2 = d.textlength(mono_part, font=font_for(size, False, True))
        x0 = cx - (w1 + 8 + w2) / 2
        text(x0, y, cjk_part, size, color, anchor="lm")
        text(x0 + w1 + 8, y, mono_part, size, color, mono=True, anchor="lm")

    # ---- 抬头 ----
    text(60, 28, "不写 newline=''，文本层再翻一次：csv 写的 \\r\\n 落盘成了 \\r\\r\\n", 30, INK, bold=True)
    text(60, 80, "csv 模块的行结束符写死是 \\r\\n（RFC 4180 惯例）；Windows 文本模式又把其中的 \\n 翻成 \\r\\n。Linux 的 os.linesep 是 \\n，不翻译。", 16, MUTED)

    # ---- Windows 泳道 ----
    text(60, 126, "Windows：两层叠加", 18, INK, bold=True)

    # Box A：csv.writer 写的
    panel(60, 158, 400, 170, WHITE)
    text(84, 172, "csv.writer 写的", 14, MUTED)
    rows_a = ["name,note", 'alice,"x,y"', 'bob,"q""z"']
    for i, r in enumerate(rows_a):
        y = 206 + i * 30
        b = text(84, y, r, 17, INK, mono=True)
        text(b[2] + 2, y, "\\r\\n", 17, GREEN, mono=True)
    text(84, 296, "行尾 \\r\\n，csv 自己掌管", 13, MUTED)

    arrow(470, 540, 243)

    # Box B：文本层翻译
    panel(550, 158, 300, 170, WHITE)
    text(700, 172, "Windows 文本层（默认翻译）", 14, MUTED, anchor="mm")
    text(700, 238, "\\n → \\r\\n", 26, INK, mono=True, anchor="mm")
    text(700, 284, "os.linesep = \\r\\n", 14, MUTED, anchor="mm")

    arrow(860, 930, 243)

    # Box C：落盘字节
    panel(940, 158, 400, 170, WHITE)
    text(964, 172, "落盘字节", 14, MUTED)
    for i, r in enumerate(rows_a):
        y = 206 + i * 30
        b = text(964, y, r, 17, INK, mono=True)
        c = text(b[2] + 2, y, "\\r", 17, RED, mono=True)
        text(c[2] + 2, y, "\\r\\n", 17, INK, mono=True)
    text(964, 296, "每行多一个 \\r（红）", 13, RED)

    # ---- 读回 ----
    text(60, 366, "csv.reader 读回：", 17, INK, bold=True)
    chips = [('name,note', False), ('[]', True), ('alice,"x,y"', False), ('[]', True), ('bob,"q""z"', False), ('[]', True)]
    cx = 280
    for label, empty in chips:
        wch = 160
        if with_text:
            d.rectangle([cx, 356, cx + wch, 394], fill=RED_TINT if empty else WHITE, outline=LINE)
        text(cx + wch // 2, 375, label, 15, RED if empty else INK, mono=True, anchor="mm")
        cx += wch + 14
    text(60, 416, "写进 3 行、读出 6 行。DictReader 和 pandas 把空行吞掉、读成 2 行——文件坏了，行数看着却是对的。", 15, MUTED)

    # ---- Linux 泳道 ----
    text(60, 474, "Linux：没有这层翻译", 18, GREEN, bold=True)
    panel(60, 506, 300, 72, WHITE)
    centered_pair(210, 542, "csv 写", "\\r\\n", GREEN, 18)
    arrow(370, 430, 542)
    panel(440, 506, 380, 72, WHITE)
    text(630, 542, "os.linesep = \\n，文本层不翻译", 16, INK, anchor="mm")
    arrow(830, 890, 542)
    panel(900, 506, 340, 72, WHITE)
    centered_pair(1070, 542, "落盘", "\\r\\n", GREEN, 18)
    arrow(1250, 1300, 542)
    text(1310, 542, "读回 3 行", 18, GREEN, bold=True, anchor="lm")
    text(60, 606, "带不带 newline='' 字节完全相同（WSL 实测）——这个坑只在 Windows 上成立。", 14, MUTED)

    # ---- 底部判据 ----
    d.rectangle([60, 650, 1340, 652], fill=LINE)
    segs.append((60, 651, 1340, 651))
    text(60, 670, "判据：写 CSV 开文件必带 newline=''；写完读字节搜 \\r\\r\\n，搜到就是漏了。", 18, INK)
    text(60, 706, "已经打坏的文件：csv.reader 读入、if row 跳过空行、带 newline='' 写回，行结束符就干净了。", 14, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_byte_layers.png"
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