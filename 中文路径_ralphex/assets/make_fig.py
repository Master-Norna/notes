"""Draw the quotePath two-forms figure for the ralphex #485 post.

One input (git's C-quoted porcelain line) split into two columns:
before the fix (quoted form reaches the comparison as-is) and after
(unquote folds it back to the plain name). Rows are the stages of the
comparison; verdict chips and consequences close the figure.
"""

from __future__ import annotations

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

OUT = pathlib.Path(__file__).with_name("quote-align.png")

INK = "#2b2b2b"
INK_SOFT = "#5a5a5a"
LINE = "#d8d3c8"
PAPER = "#fbfaf7"
NEUTRAL = "#f2efe8"
RED = "#bf3b2b"
RED_FILL = "#fbe6e2"
GREEN = "#0f7f63"
GREEN_FILL = "#dff0e9"
GREY = "#8b857a"

CJK = "Microsoft YaHei"
MONO = "Consolas"
for f in (CJK, MONO):
    if font_manager.findfont(f, fallback_to_default=False) is None:
        raise SystemExit(f"{f} not found")
plt.rcParams["font.family"] = CJK
plt.rcParams["axes.unicode_minus"] = False

FIGSIZE = (16, 9)
DPI = 100

fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=PAPER)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

texts: list = []
boxed_texts: list = []

LX, RX = 0.40, 0.815          # column centres
BW, BH = 0.33, 0.075          # stage box size


def text(x, y, s, size=13, color=INK, weight="normal", ha="center", va="center",
         mono=False):
    t = ax.text(
        x, y, s, fontsize=size, color=color, fontweight=weight,
        ha=ha, va=va, transform=ax.transAxes,
        family=MONO if mono else CJK,
    )
    texts.append(t)
    return t


def box(x, y, s, edge, fill, size=12.5, weight="normal", mono=False,
        w=BW, h=BH, bw=None):
    patch = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.006,rounding_size=0.012",
        facecolor=fill, edgecolor=edge, linewidth=1.6,
        transform=ax.transAxes, zorder=2,
    )
    ax.add_patch(patch)
    t = text(x, y, s, size=size, color=bw or (edge if edge != GREY else INK),
             weight=weight, mono=mono)
    boxed_texts.append((t, patch))
    return patch


QUOTED = r'"docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"'
PLAIN = "docs/plans/修复登录.md"

# --- header -----------------------------------------------------------------
text(0.5, 0.952, "同一个文件，两种比较形态", size=25, weight="bold")
text(
    0.5, 0.90,
    "core.quotePath 默认 true：git 把非 ASCII 路径整体 C 引号化印出，比较的另一端是调用方手里的裸名",
    size=14.5, color=INK_SOFT,
)
text(LX, 0.838, "修前：引号形式原样到手", size=15, color=RED, weight="bold")
text(RX, 0.838, "修后：unquote 折回来", size=15, color=GREEN, weight="bold")

# --- row 1: git output (identical in both columns) ---------------------------
R1 = 0.728
text(0.115, R1, "git 印出的那一行", size=13, color=INK_SOFT, weight="bold")
for cx in (LX, RX):
    box(cx, R1, QUOTED, GREY, NEUTRAL, size=11, mono=True)
    text(cx, R1 - 0.066, "4 个汉字 → 36 个八进制位，外套一对双引号",
         size=11, color=INK_SOFT)

# transition: left = as-is, right = unquote mapping
text(LX - 0.048, 0.613, "↓", size=14, color=GREY)
text(LX - 0.018, 0.613, "原样返回", size=11.5, color=INK_SOFT, ha="left")
text(
    RX, 0.613,
    r"unquote：\344\277\256→修 … \345\275\225→录",
    size=11, color=INK,
)

# --- row 2: what the parser hands to the comparison --------------------------
R2 = 0.545
text(0.115, R2, "解析器交给比较的", size=13, color=INK_SOFT, weight="bold")
box(LX, R2, QUOTED, RED, RED_FILL, size=11, mono=True)
box(RX, R2, PLAIN, GREEN, GREEN_FILL, size=12)

# --- row 3: the caller's rel --------------------------------------------------
R3 = 0.375
for cx in (LX, RX):
    text(cx, (R2 + R3) / 2 + 0.008, "↓", size=14, color=GREY)
text(0.115, R3, "调用方手里的 rel", size=13, color=INK_SOFT, weight="bold")
for cx in (LX, RX):
    box(cx, R3, PLAIN, GREY, NEUTRAL, size=12)

# --- verdict ------------------------------------------------------------------
VY = 0.26
box(LX, VY, "× 逐位比：18 个位置全错", RED, RED_FILL, size=13, weight="bold", w=0.30, h=0.06)
box(RX, VY, "√ 逐位相等", GREEN, GREEN_FILL, size=13, weight="bold", w=0.30, h=0.06)

# --- consequences ---------------------------------------------------------------
text(LX, 0.175, "11 个 docs/plans/ 字符各错一格，转义序列对到的是汉字",
     size=12.5, color=RED)
text(LX, 0.145, "唯一的 dirty 文件是计划自己 → 算成「别人的改动」，中止",
     size=12.5, color=RED)
text(RX, 0.175, "被认成计划文件，跳过", size=12.5, color=GREEN)
text(RX, 0.145, "没有 dirty，门禁放行", size=12.5, color=GREEN)

text(
    0.5, 0.055,
    "EqualFold 只豁免大小写；引号、八进制这些表示形状，它一个都不认",
    size=13, color=INK_SOFT,
)

# --- text-box checks -------------------------------------------------------
fig.canvas.draw()
renderer = fig.canvas.get_renderer()
boxes = []
for t in texts:
    patch = t.get_bbox_patch()
    bb = patch.get_window_extent(renderer) if patch else t.get_window_extent(renderer)
    boxes.append((t, bb))

problems = []
for i in range(len(boxes)):
    for j in range(i + 1, len(boxes)):
        a, b = boxes[i][1], boxes[j][1]
        if a.overlaps(b):
            problems.append(
                f"overlap: {boxes[i][0].get_text()!r} <-> {boxes[j][0].get_text()!r}"
            )

boxed_ids = set()
for t, patch in boxed_texts:
    boxed_ids.add(id(t))
    bb = t.get_window_extent(renderer)
    pb = patch.get_window_extent(renderer)
    if not (pb.x0 <= bb.x0 and pb.x1 >= bb.x1 and pb.y0 <= bb.y0 and pb.y1 >= bb.y1):
        problems.append(f"text outside its box: {t.get_text()!r}")

patches = [patch.get_window_extent(renderer) for _, patch in boxed_texts]
for t, bb in boxes:
    if id(t) in boxed_ids:
        continue
    for pb in patches:
        if bb.overlaps(pb):
            problems.append(f"non-box text overlaps a box: {t.get_text()!r}")

width, height = fig.bbox.width, fig.bbox.height
for t, bb in boxes:
    if bb.x0 < -0.5 or bb.y0 < -0.5 or bb.x1 > width + 0.5 or bb.y1 > height + 0.5:
        problems.append(f"outside canvas: {t.get_text()!r} {bb}")

fig.savefig(OUT, dpi=DPI, facecolor=PAPER)
print(f"wrote {OUT} ({width:.0f}x{height:.0f})")
if problems:
    print("\n".join(problems))
    raise SystemExit(1)
print(f"checked {len(boxes)} text boxes: no overlap, no out-of-bounds")
