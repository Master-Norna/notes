"""重绘《Compress-Archive 5.1：zip 条目分隔符用反斜杠》一文的配图。

fig1_two_fates.png：5.1 与 7 打的包只差一个分隔符字节（\\ 与 /），同一个 5.1
的包到两处解压：Windows 解压层把 \\ 当分隔符、目录树恢复；Linux 按规范把 \\
当普通字符、解出名字带反斜杠的平铺文件。图只承载「一个字节、两种命运」；
合规对照表与自查命令留给正文。
依据：本机实测（probe-carch.ps1 / probe-wsl-zip.py / probe-expand.ps1 /
probe-zip-extra.ps1，见 .yan/素材探查_20261218/记录.md）。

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

W, H = 1400, 730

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

    def arrow(x0, y0, x1, y1):
        d.line((x0, y0, x1, y1), fill=MUTED, width=3)
        segs.append((x0, y0, x1, y1))

    # ---- 抬头 ----
    text(60, 28, "只差一个分隔符字节：Windows 解出目录树，Linux 解出带 \\ 的平铺文件", 30, INK, bold=True)
    text(60, 80, "ZIP 规范（PKWARE APPNOTE）规定条目路径用 / 作分隔符；5.1 的 Compress-Archive 写的是 \\（#4975），7 重写后合规。", 16, MUTED)

    # ---- 条目名对照 ----
    panel(60, 118, 620, 92, WHITE)
    text(84, 132, "5.1 的 Compress-Archive 写进包的条目名", 14, MUTED)
    text(370, 176, "sub\\a.txt", 26, RED, bold=True, mono=True, anchor="mm")
    text(560, 182, "不合规", 14, RED, anchor="mm")

    panel(720, 118, 620, 92, WHITE)
    text(744, 132, "7 的 Compress-Archive 写进包的条目名", 14, MUTED)
    text(1030, 176, "sub/a.txt", 26, GREEN, bold=True, mono=True, anchor="mm")
    text(1210, 182, "合规", 14, GREEN, anchor="mm")

    # ---- 分叉箭头 ----
    text(60, 232, "同一个 5.1 的包，送到两处解压：", 16, INK, bold=True)
    arrow(300, 258, 180, 296)
    arrow(300, 258, 1000, 296)

    # ---- 左泳道：Windows ----
    panel(60, 300, 620, 250, WHITE)
    text(84, 316, "在 Windows 解：Expand-Archive（5.1、7 实测都一样）", 17, INK, bold=True)
    text(84, 348, "Windows 的工具把 \\ 当分隔符", 14, MUTED)
    text(100, 386, "sub\\", 18, INK, mono=True)
    text(140, 420, "nested\\", 18, INK, mono=True)
    text(180, 454, "b.txt", 18, INK, mono=True)
    text(340, 420, "→ 目录树完整恢复", 17, GREEN, bold=True)
    text(84, 500, "同机压缩、解压一切正常，跟用哪个壳无关——容错是 Windows 解压层给的。", 13, MUTED)

    # ---- 右泳道：Linux ----
    panel(720, 300, 620, 250, WHITE)
    text(744, 316, "在 Linux 解：unzip / Python zipfile", 17, INK, bold=True)
    text(744, 348, "按规范实现的工具把 \\ 当普通字符", 14, MUTED)
    if with_text:
        d.rectangle([760, 382, 1300, 420], fill=RED_TINT, outline=LINE)
        d.rectangle([760, 430, 1300, 468], fill=RED_TINT, outline=LINE)
    text(780, 401, "sub\\a.txt", 18, RED, mono=True, anchor="lm")
    text(780, 449, "sub\\nested\\b.txt", 18, RED, mono=True, anchor="lm")
    text(744, 500, "目录树整个丢失：没有 sub/ 目录，脚本按 sub/a.txt 找文件全部落空。", 13, RED)

    # ---- tar 陷阱 ----
    text(60, 578, "会骗人的地方：tar.exe -tf 列 5.1 的包显示 sub/a.txt——那是 bsdtar 读取时把 \\ 归一化了，包里的字节仍是 \\。", 15, INK)
    text(60, 606, "合规判据以 Linux 侧 zipfile 读到的 namelist 为准，别拿 tar -tf 当数。", 14, MUTED)

    # ---- 底部判据 ----
    d.rectangle([60, 646, 1340, 648], fill=LINE)
    segs.append((60, 647, 1340, 647))
    text(60, 666, "判据：跨系统发包用 7 的 Compress-Archive、tar.exe 或 Python zipfile，三者都写合规的 /；已打了 5.1 的包，发出去之前先列条目搜 \\。", 18, INK)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_two_fates.png"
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