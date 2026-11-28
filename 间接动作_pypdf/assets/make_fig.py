"""Draw the indirect-action figure for the pypdf #4373 post.

One chain (page /AA slot -> action dictionaries -> null) drawn top, the
code accesses hanging at the spot they land on: the two that follow the
reference (green) against the three that receive the reference itself
or walk into the null tail (red). Footer states the fix.
"""

from __future__ import annotations

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

OUT = pathlib.Path(__file__).with_name("indirect-access.png")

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

FIGSIZE = (18, 9)
DPI = 100

fig = plt.figure(figsize=FIGSIZE, dpi=DPI, facecolor=PAPER)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

texts: list = []
boxed_texts: list = []


def text(x, y, s, size=13, color=INK, weight="normal", ha="center", va="center",
         mono=False):
    t = ax.text(
        x, y, s, fontsize=size, color=color, fontweight=weight,
        ha=ha, va=va, transform=ax.transAxes,
        family=MONO if mono else CJK,
    )
    texts.append(t)
    return t


def box(cx, cy, main, edge, fill, size=11.5, weight="normal", mono=False,
        w=0.17, h=0.08, sub=None, sub_size=9, dashed=False):
    patch = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle="round,pad=0.006,rounding_size=0.012",
        facecolor=fill, edgecolor=edge, linewidth=1.6,
        linestyle="--" if dashed else "-",
        transform=ax.transAxes, zorder=2,
    )
    ax.add_patch(patch)
    if sub is None:
        t = text(cx, cy, main, size=size, color=edge if edge != GREY else INK,
                 weight=weight, mono=mono)
        boxed_texts.append((t, patch))
    else:
        t1 = text(cx, cy + 0.013, main, size=size, color=edge if edge != GREY else INK,
                  weight=weight, mono=mono)
        t2 = text(cx, cy - 0.017, sub, size=sub_size, color=INK_SOFT)
        boxed_texts.append((t1, patch))
        boxed_texts.append((t2, patch))
    return patch


def chip(cx, cy, s, w, edge, fill, size=11, h=0.05, dashed=False, color=None):
    patch = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle="round,pad=0.006,rounding_size=0.010",
        facecolor=fill, edgecolor=edge, linewidth=1.5,
        linestyle="--" if dashed else "-",
        transform=ax.transAxes, zorder=2,
    )
    ax.add_patch(patch)
    t = text(cx, cy, s, size=size, color=color or (edge if edge != GREY else INK))
    boxed_texts.append((t, patch))
    return patch


def vline(x, y1, y2, color=GREY, lw=1.1):
    ax.plot([x, x], [y1, y2], color=color, linewidth=lw, zorder=1,
            transform=ax.transAxes)


def arrow(x1, x2, y=0.775):
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.4),
                transform=ax.transAxes, zorder=1)


# --- header -----------------------------------------------------------------
text(0.5, 0.958, "指针都落在对的字典上", size=25, weight="bold")
text(
    0.5, 0.902,
    "间接引用是对象语法的普通形式；同一个类，下标访问自动解引用，继承来的 get() 原样返回",
    size=14, color=INK_SOFT,
)

# --- the chain ---------------------------------------------------------------
CY = 0.775
box(0.085, CY, "Page", GREY, NEUTRAL, size=12.5, weight="bold", w=0.115,
    sub="/AA 直存")
box(0.335, CY, "15 0 obj", INK, NEUTRAL, mono=True, w=0.17,
    sub="动作字典（/S /JS /Next）")
box(0.585, CY, "16 0 obj", INK, NEUTRAL, mono=True, w=0.17,
    sub="动作字典（/S /Next）")
box(0.82, CY, "null", GREY, NEUTRAL, mono=True, size=11, w=0.08, dashed=True)

arrow(0.1425, 0.249)
text(0.196, 0.832, "/O → 15 0 R", size=10.5, mono=True, color=INK_SOFT)
arrow(0.42, 0.499)
text(0.4595, 0.832, "/Next → 16 0 R", size=10.5, mono=True, color=INK_SOFT)
arrow(0.67, 0.777)
text(0.7235, 0.832, "/Next → null", size=10.5, mono=True, color=INK_SOFT)

text(0.5, 0.872, "文件里的形状：指向物全是对的动作字典，末端 null 收尾",
     size=12, color=INK_SOFT)

# --- green: the two accesses that follow the reference ------------------------
vline(0.085, 0.734, 0.643, color=GREEN)
chip(0.085, 0.614, "L112  get_object()  显式解", 0.175, GREEN, GREEN_FILL, size=10.5)
chip(0.085, 0.545, "L127  下标，自动解", 0.145, GREEN, GREEN_FILL, size=10.5)

# --- red: the accesses that do not -------------------------------------------
vline(0.196, 0.734, 0.468)
chip(0.196, 0.442, "×  L140  .get(\"/O\")", 0.155, RED, RED_FILL, size=11)
text(0.196, 0.372, "拿到的是引用本身", size=10.5, color=RED)
text(0.196, 0.340, "ParseError: received type IndirectObject",
     size=10, mono=True, color=RED)

vline(0.4595, 0.734, 0.468)
chip(0.4595, 0.442, "×  L150  .get(\"/Next\")", 0.185, RED, RED_FILL, size=11)
text(0.4595, 0.372, "拿到的是引用本身", size=10.5, color=RED)
text(0.4595, 0.340, "TypeError：手里的引用既非字典也非数组（数组末端 L168 同形）",
     size=10, color=RED)

vline(0.7235, 0.734, 0.468)
chip(0.7235, 0.442, "×  L468 下标解到 null，照进循环", 0.215, RED, RED_FILL, size=11)
text(0.7235, 0.372, "下一轮 L445 裸读 indirect_reference", size=10.5, color=RED)
text(0.7235, 0.340, "AttributeError —— 克隆路径，不经 add_action", size=10, color=RED)

# --- ghost: the shape hidden behind the first crack ---------------------------
chip(0.45, 0.245,
     "L445 裸读也炸直建的字典（add_action 追加的新动作）—— 6.x 里第一道错先拦在门口，走不到这里",
     0.46, GREY, NEUTRAL, size=9.5, color=INK_SOFT, dashed=True)

# --- fix ----------------------------------------------------------------------
text(
    0.5, 0.135,
    "修复：裸取之后各补一次 get_object() —— 报错从此报指向物的实际类型；head 保留原引用，只修读，结构不动",
    size=11.5, color=GREEN, weight="bold",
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
