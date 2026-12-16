"""《他交过两千四百行，也交过一行》的配图：九个 PR 的往返时长。

fig2_contrib.png：横向条形，条长 = 从开 PR 到合并（或关闭）的小时数，对数横轴。
  左侧标 PR 号与改动行数，右侧标时长。
  唯一没合并的 #11 用灰色斜纹；最长的 #17 与最短的 #109 各一条引导注。

数据来源：GitHub PR 的 createdAt 与 mergedAt/closedAt（UTC），
见 .yan/贡献线_言/记录.md 的核对表。

在本目录运行：python make_fig.py
设 CJK_FONT / CJK_FONT_BOLD / MONO_FONT 可覆盖字体路径。
"""
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
GREY = "#9aa5a9"
BG = "#f6f5f0"
TINT = "#eceded"

W, H = 1400, 748

TITLE = ImageFont.truetype(str(FONT_BOLD), 32)
SUB = ImageFont.truetype(str(FONT), 22)
LABEL = ImageFont.truetype(str(MONO), 24)
LINES = ImageFont.truetype(str(FONT), 21)
VALUE = ImageFont.truetype(str(FONT), 22)
NOTE = ImageFont.truetype(str(FONT), 21)

# (PR, 改动行数, 小时, 状态)
ROWS = [
    (11, 2406, 316.20, "closed"),
    (15, 474, 104.18, "merged"),
    (17, 2986, 220.68, "merged"),
    (75, 394, 101.71, "merged"),
    (103, 488, 15.14, "merged"),
    (105, 403, 4.04, "merged"),
    (109, 1, 0.42, "merged"),
    (111, 723, 14.17, "merged"),
    (117, 9, 8.86, "merged"),
]

HUMAN = {
    11: "13 天 4 时",
    15: "4 天 8 时",
    17: "9 天 5 时",
    75: "4 天 6 时",
    103: "15.1 时",
    105: "4.0 时",
    109: "25 分",
    111: "14.2 时",
    117: "8.9 时",
}

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

d.text((64, 44), "九个 PR，八次合并", font=TITLE, fill=INK)
d.text((64, 92), "条长是往返时长：从开 PR 到合并（或关闭）。横轴对数，单位小时。",
       font=SUB, fill=MUTED)

# 绘图区
X0, X1 = 360, 1116
LO, HI = 0.30, 400.0
l0, l1 = math.log10(LO), math.log10(HI)


def x_of(hours: float) -> float:
    return X0 + (math.log10(hours) - l0) / (l1 - l0) * (X1 - X0)


TOP = 172
BAR = 30
GAP = 22
step = BAR + GAP

# 纵向刻度线
for h, lab in ((1, "1 时"), (24, "1 天"), (240, "10 天")):
    x = x_of(h)
    d.line([(x, TOP - 14), (x, TOP + step * len(ROWS) - GAP + 6)], fill=LINE, width=1)
    d.text((x - 16, TOP + step * len(ROWS) - GAP + 14), lab, font=NOTE, fill=MUTED)

for i, (pr, lines, hours, state) in enumerate(ROWS):
    y = TOP + i * step
    merged = state == "merged"
    x_end = x_of(hours)
    width = max(3, x_end - X0)

    if merged:
        d.rectangle([X0, y, X0 + width, y + BAR], fill=RED)
    else:
        d.rectangle([X0, y, X0 + width, y + BAR], fill=TINT, outline=GREY, width=2)
        # 斜线阴影，表明未合并
        for k in range(0, int(width), 14):
            d.line([(X0 + k, y + BAR), (min(X0 + k + 10, X0 + width), y)], fill=GREY, width=1)

    d.text((64, y + 4), f"#{pr}", font=LABEL, fill=INK if merged else MUTED)
    d.text((150, y + 6), f"{lines:,} 行", font=LINES, fill=MUTED if not merged else INK)

    tail = HUMAN[pr] + (" · 关闭" if not merged else "")
    d.text((x_end + 14, y + 5), tail, font=VALUE, fill=MUTED if not merged else INK)

# 一条引导注
d.text((64, TOP + step * len(ROWS) + 26),
       "行数不是门槛：#17 是最大的一笔（2,986 行），合了；#11 少五百八十行，方向被否。",
       font=NOTE, fill=MUTED)

img.save(HERE / "fig2_contrib.png")
print("wrote", HERE / "fig2_contrib.png")
