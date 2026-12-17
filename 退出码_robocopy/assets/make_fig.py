"""重绘《robocopy 退出码》一文的配图。

fig1_exit_axis.png：robocopy 退出码的一道界。横轴 0→16：左区（绿）是「干完区」——
0–7 都是位标志的组合（1 复制了、2 目标有多余、4 类型不匹配、3=1+2、5=1+4、6=2+4、
7=1+2+4）；右区（红）是真错区——8 有文件没复制成（可重试）、16 严重错误。红虚线
标出常见误判「-ne 0 从 1 起全标失败」切在哪；文档原话「any value equal to or
greater than 8 indicates that there was at least one failure」就是 8 这条真界线。
底部判据：「非零即失败」是多数命令的惯例，robocopy 不跟。

图只承载「0–7 / ≥8 这条界 + 位组合」的空间结构；逐场景实测留给正文表格。
依据：本机实测（probe-robocopy.ps1，见 .yan/退出码_robocopy/记录.md）与微软
robocopy 文档（Exit (return) codes 一节，2026-12-17 访问）。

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

W, H = 1400, 700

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

    def line(pts, color=INK, width=2, head=False):
        d.line(pts, fill=color, width=width, joint="curve")
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            segs.append((x0, y0, x1, y1))
        if head:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            if y1 > y0:
                d.polygon([(x1, y1), (x1 - 7, y1 - 12), (x1 + 7, y1 - 12)], fill=color)
            elif x1 > x0:
                d.polygon([(x1, y1), (x1 - 12, y1 - 7), (x1 - 12, y1 + 7)], fill=color)

    def dashed_h(x0, x1, y, color, dash=10, gap=8, width=2):
        x = x0
        while x < x1:
            xe = min(x + dash, x1)
            d.line([(x, y), (xe, y)], fill=color, width=width)
            segs.append((x, y, xe, y))
            x = xe + gap

    def tint_panel(x0, x1, y0, y1, fill, bar):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        if bar is not None:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    # ---- 抬头 ----
    text(60, 36, "robocopy 的退出码是位标志：0–7 都算「干完」，≥8 才是真错", 38, INK, bold=True)
    text(60, 96, "第一次成功复制就是 exit=1；常见检查 -ne 0 会把它标成 FAILED。", 20, MUTED)

    # ---- 轴与两区：x(v) = 130 + 71v；8 在 x=698，16 在 x=1266 ----
    tint_panel(110, 698, 210, 430, GREEN_TINT, GREEN)
    tint_panel(703, 1278, 210, 430, RED_TINT, None)
    # 真界线：值 8，在刻度标签处让出一截，视觉上从轴后穿过
    d.rectangle([698, 210, 703, 336], fill=RED)
    d.rectangle([698, 368, 703, 430], fill=RED)
    text(698, 174, "真界线：≥8", 18, RED, bold=True, anchor="mt")

    text(140, 238, "干完区 · 都办完了", 20, GREEN, bold=True)
    text(140, 278, "3=1+2 · 5=1+4 · 6=2+4 · 7=1+2+4", 15, MUTED)
    text(728, 238, "真错区 · 至少一次失败", 20, RED, bold=True)
    text(728, 278, "8 可重试的失败 · 16 命令本身没跑成", 15, MUTED)

    line([(130, 330), (1266, 330)], color=INK, width=2)   # 轴
    for v in (0, 1, 2, 3, 4, 5, 6, 7, 8, 16):
        x = 130 + 71 * v
        line([(x, 325), (x, 335)], color=INK, width=2)
        text(x, 344, str(v), 15, INK, anchor="mt")

    # 误判线：-ne 0 从 1 起全标失败
    dashed_h(201, 694, 392, RED)
    text(218, 402, "-ne 0 把这一段全标成失败", 14, RED)

    # ---- 位 chip ----
    chips = [
        ("1 · 0b0001", "复制了文件", GREEN),
        ("2 · 0b0010", "目标有多余文件", GREEN),
        ("4 · 0b0100", "类型不匹配", GREEN),
        ("8 · 0b1000", "有文件没复制成", RED),
        ("16 · 0b10000", "严重错误", RED),
    ]
    for i, (code, meaning, color) in enumerate(chips):
        x0 = 60 + i * 268
        d.rectangle([x0, 480, x0 + 248, 548], fill=WHITE, outline=LINE)
        d.rectangle([x0, 480, x0 + 5, 548], fill=color)
        text(x0 + 18, 494, code, 17, INK, bold=True, mono=True)
        text(x0 + 18, 522, meaning, 15, MUTED)

    # ---- 底部判据 ----
    line([(60, 596), (1340, 596)], color=LINE, width=2)
    text(60, 614, "判据：「非零即失败」是多数命令的惯例，robocopy 不跟——", 18, MUTED)
    text(60, 644, "0 到 7 都算「这轮干完了」，≥8 才是真错。", 18, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_exit_axis.png"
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