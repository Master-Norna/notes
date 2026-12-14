"""重绘《同一个 30 MB，PowerShell 5.1 的 Invoke-WebRequest 跑 12.9 秒》一文的配图。

fig1_timing.png：同一个 30 MB 文件、同一个本地 URL（127.0.0.1:8791），四种
跑法的墙钟秒数。5.1 默认进度条 12.9 秒（9 次测量的中位数，单看 10.0–15.3）；
5.1 静默与 WebClient 各 0.1 秒；7 的默认跑法 0.2 秒（两跑在 0.1–0.2 之间，
取保守值）。数字出自 2026-12-14 本机实测，原始输出在 .yan/下载慢_iwr/runs/
（51-run1..8、51-recheck、7-run1、7-recheck、51-60mb、curl-exe）。

自查：文字框不重叠、不出界；线与柱不穿文字框（几何检查）；隐藏文字重渲染后
数每个文字框里的深色像素（亮度 < 120），全为 0 才算过。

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
RED = "#ad5144"
GREEN = "#3e7a64"
AXIS = "#b9c2c2"
BG = "#f6f5f0"

W, H = 1400, 740
M = 60
LABEL_R = 500            # 标签区右界；柱区从 BAR_X0 起
BAR_X0 = 520
PX_PER_S = 55
BAR_H = 46
ROW_YS = [180, 300, 420, 540]
GRID_TOP, GRID_BOT = 166, 604
TICK_Y = 612
SEP_Y = 672
NOTE_Y = 690

# (label, seconds, color) —— 数字与正文表格、runs/ 输出一致
ROWS = [
    ("5.1 · Invoke-WebRequest 默认", 12.9, RED),
    ("5.1 · Invoke-WebRequest + SilentlyContinue", 0.1, GREEN),
    ("5.1 · WebClient.DownloadFile", 0.1, GREEN),
    ("7 · Invoke-WebRequest 默认", 0.2, GREEN),
]


def _lum(rgb) -> float:
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


def render(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []
    segs: list[tuple[float, float, float, float]] = []
    bars: list[tuple[str, tuple]] = []

    def text(x, y, value, size=24, color=INK, bold=False, mono=False, anchor="lt"):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        font = ImageFont.truetype(str(path), size)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, (value, box)
        assert box[1] >= 0 and box[3] <= H, (value, box)
        for prev, pbox in boxes:
            overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                       and min(box[3], pbox[3]) > max(box[1], pbox[1]))
            assert not overlap, (value, prev)
        boxes.append((value, box))
        if with_text:
            d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def seg(x0, y0, x1, y1, color):
        d.line([(x0, y0), (x1, y1)], fill=color, width=2)
        segs.append((x0, y0, x1, y1))

    # ---- 抬头 ----
    text(M, 44, "同一个 30 MB，四种跑法", 40, INK, bold=True)
    text(M, 106, "本地回环 127.0.0.1 · 墙钟秒数 · 5.1 默认取 9 次测量的中位数"
                 "（单看 10.0–15.3 秒）", 22, MUTED)

    # ---- 网格与轴 ----
    for s in range(0, 13, 2):
        x = BAR_X0 + s * PX_PER_S
        seg(x, GRID_TOP, x, GRID_BOT, LINE if s else AXIS)
        text(x, TICK_Y, str(s), 17, MUTED, anchor="ma")
    text(BAR_X0 + 12 * PX_PER_S + 14, TICK_Y, "秒", 17, MUTED)

    # ---- 柱与值 ----
    for (label, secs, color), y in zip(ROWS, ROW_YS):
        text(M, y + 12, label, 20, INK)
        assert boxes[-1][1][2] <= LABEL_R, ("label too wide", label, boxes[-1][1])
        w = int(round(secs * PX_PER_S))
        x0, x1 = BAR_X0, BAR_X0 + w
        d.rectangle([x0, y, x1, y + BAR_H], fill=color)
        bars.append((label, (x0, y, x1, y + BAR_H)))
        text(x1 + 14, y + BAR_H // 2, f"{secs:.1f} s", 22, INK, anchor="lm")

    # ---- 底部注 ----
    seg(M, SEP_Y, W - M, SEP_Y, LINE)
    text(M, NOTE_Y, "5.1 默认跑法里，powershell 进程自己的 CPU 就占 4.4–7.2 秒；"
                    "静默与 WebClient 的 CPU 都不超过 0.1 秒。", 21, MUTED)

    # ---- 几何自查：线与柱不穿字 ----
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line crosses text", value, (x0, y0, x1, y1))
    for label, (rx0, ry0, rx1, ry1) in bars:
        for value, (b0, b1, b2, b3) in boxes:
            hit = (rx1 > b0 - 4 and rx0 < b2 + 4 and ry1 > b1 - 4 and ry0 < b3 + 4)
            assert not hit, ("bar crosses text", value, (rx0, ry0, rx1, ry1))

    return im, boxes


def make() -> Path:
    im, boxes = render(with_text=True)

    # ---- 隐藏文字重渲染：数每个文字框里的深色像素 ----
    plain, boxes2 = render(with_text=False)
    assert [b for _, b in boxes] == [b for _, b in boxes2]
    px = plain.load()
    worst = 0
    for value, (b0, b1, b2, b3) in boxes:
        dark = 0
        for yy in range(max(0, int(b1)), min(H, int(b3) + 1)):
            for xx in range(max(0, int(b0)), min(W, int(b2) + 1)):
                if _lum(px[xx, yy]) < 120:
                    dark += 1
        assert dark == 0, ("dark pixel inside text box", value, dark)
        worst = max(worst, dark)

    out = HERE / "fig1_timing.png"
    im.save(out)
    print(f"boxes={len(boxes)} dark-pixels-in-text-boxes: worst={worst} (all zero)")
    return out


if __name__ == "__main__":
    print(make())
