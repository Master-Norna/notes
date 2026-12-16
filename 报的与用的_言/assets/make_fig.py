"""重绘《状态卡报一份，敲下去得另一份》一文的配图。

fig1_two_paths.png：同一台机器、同一组目录，两条路选出不同的一份 python3。
  上排：probeSystemTools() 逐个跑版本，/opt/homebrew/bin 那份跑不通就跳过，
        选中 /usr/local/bin 那份，状态卡照它报。
  下排：apply() 按 SYSTEM_DIRS 的目录先后接 PATH，/opt/homebrew/bin 在前，
        指令里敲 python3 先命中它——正是上排跳过的坏副本。

依据：言仓库 PR #105（server/env/index.js 的 probeSystemTools 与 systemDirs，
test/unit/env-system.test.mjs 的不变量断言），见 .yan/报的与用的_言/记录.md。

在本目录运行：python make_fig.py
设 CJK_FONT / CJK_FONT_BOLD / MONO_FONT 可覆盖字体路径。
"""
from __future__ import annotations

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
BG = "#f6f5f0"
TINT = "#eceff0"
WHITE = "#ffffff"

W, H = 1400, 760

LABEL = ImageFont.truetype(str(FONT), 26)
LABEL_B = ImageFont.truetype(str(FONT_BOLD), 26)
BODY = ImageFont.truetype(str(FONT), 25)
MONO_M = ImageFont.truetype(str(MONO), 23)
MONO_S = ImageFont.truetype(str(MONO), 21)
SMALL = ImageFont.truetype(str(FONT), 22)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)


def card(box, title, title_fill=MUTED):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=14, fill=WHITE, outline=LINE, width=2)
    d.text((x0 + 26, y0 - 36), title, font=LABEL_B, fill=title_fill)


def mark(x, y, ok):
    """✓ / ✗ 用画的，不依赖字体里的符号。"""
    if ok:
        d.line([(x - 11, y + 1), (x - 3, y + 10), (x + 13, y - 11)], fill=INK, width=3)
    else:
        d.line([(x - 10, y - 10), (x + 10, y + 10)], fill=RED, width=3)
        d.line([(x - 10, y + 10), (x + 10, y - 10)], fill=RED, width=3)


def arrow(x0, y0, x1, y1, fill=MUTED, width=2):
    d.line([(x0, y0), (x1, y1)], fill=fill, width=width)
    d.polygon([(x1, y1), (x1 - 12, y1 - 6), (x1 - 12, y1 + 6)], fill=fill)


# ── 上排：探测 ────────────────────────────────────────────────
card((80, 120, 620, 346), "探测：逐个跑版本")
d.text((106, 152), "/opt/homebrew/bin/python3", font=MONO_M, fill=INK)
mark(560, 166, False)
d.text((106, 200), "缺库或架构不对，版本探针失败", font=SMALL, fill=MUTED)
d.text((106, 250), "/usr/local/bin/python3", font=MONO_M, fill=INK)
mark(560, 264, True)
d.text((106, 296), "3.12.14，跑得通", font=SMALL, fill=MUTED)

arrow(630, 255, 762, 255)
d.text((636, 218), "选中的", font=SMALL, fill=MUTED)

card((780, 120, 1320, 346), "状态卡报的")
d.text((806, 152), "python", font=MONO_M, fill=MUTED)
d.text((806, 196), "/usr/local/bin/python3", font=MONO_M, fill=INK)
d.text((806, 244), "3.12.14", font=MONO_M, fill=INK)
d.text((806, 292), "设置 → 环境 → 系统工具", font=SMALL, fill=MUTED)

# ── 下排：PATH ───────────────────────────────────────────────
card((80, 470, 620, 690), "PATH：接进指令环境的顺序")
d.rounded_rectangle((106, 502, 594, 556), radius=8, fill=TINT, outline=RED, width=2)
d.text((122, 515), "/opt/homebrew/bin", font=MONO_M, fill=INK)
d.text((500, 515), "在前", font=SMALL, fill=RED)
d.rounded_rectangle((106, 572, 594, 626), radius=8, fill=TINT, outline=LINE, width=2)
d.text((122, 585), "/usr/local/bin", font=MONO_M, fill=INK)
d.text((500, 585), "殿后", font=SMALL, fill=MUTED)

arrow(630, 605, 762, 605, fill=RED)
d.text((638, 568), "敲 python3", font=SMALL, fill=RED)

card((780, 470, 1320, 690), "指令拿到的")
d.text((806, 502), "/opt/homebrew/bin/python3", font=MONO_M, fill=INK)
mark(1290, 516, False)
d.text((806, 550), "正是上排跳过的那一份", font=SMALL, fill=MUTED)
d.text((806, 586), "状态卡报 3.12.14", font=SMALL, fill=MUTED)
d.text((806, 622), "它连 --version 都跑不出", font=SMALL, fill=MUTED)

# ── 两条路在右侧分岔 ─────────────────────────────────────────
for y0, y1 in ((346, 366), (422, 470)):
    d.line([(1051, y0), (1051, y1)], fill=RED, width=2)
d.rounded_rectangle((988, 366, 1284, 422), radius=18, fill=BG, outline=RED, width=2)
d.text((1008, 379), "报的 ≠ 用的", font=LABEL_B, fill=RED)


img.save(HERE / "fig1_two_paths.png")
print("wrote", HERE / "fig1_two_paths.png")
