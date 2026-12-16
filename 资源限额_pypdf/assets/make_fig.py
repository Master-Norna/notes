"""Figure 1: the /ToUnicode pipeline and where the two limit gates sit.

Red  = the state before the fix (unbounded preparation).
Teal = a gate that limits work before it happens (#4613 in 7.3.1, #4531 in 7.2.0).
Grey = a pre-existing per-entry check.

Run:  python make_fig.py     (writes fig1_prepare.png next to this file)
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

TEAL = "#0e7c7b"
RED = "#c0392b"
GREY = "#6b6b6b"
BOX_FACE = "#f4f4f2"
BOX_EDGE = "#9a9a94"
INK = "#222222"

fig, ax = plt.subplots(figsize=(12.6, 5.4), dpi=150)
ax.set_xlim(0, 126)
ax.set_ylim(0, 54)
ax.axis("off")
fig.patch.set_facecolor("white")

texts = []  # (artist) for the overlap self-check


def box(x0, x1, y0, y1, lines, edge=BOX_EDGE, face=BOX_FACE, lw=1.3):
    ax.add_patch(
        FancyBboxPatch(
            (x0, y0), x1 - x0, y1 - y0,
            boxstyle="round,pad=0.6,rounding_size=1.6",
            linewidth=lw, edgecolor=edge, facecolor=face, zorder=2,
        )
    )
    cy = (y0 + y1) / 2
    n = len(lines)
    top = cy + (n - 1) * 2.5
    for i, (txt, color, size, weight) in enumerate(lines):
        t = ax.text(
            (x0 + x1) / 2, top - i * 5.0, txt,
            ha="center", va="center", color=color,
            fontsize=size, fontweight=weight, zorder=4,
        )
        texts.append(t)


def arrow(x_from, x_to, y, color=GREY):
    ax.add_patch(
        FancyArrowPatch(
            (x_from, y), (x_to, y),
            arrowstyle="-|>", mutation_scale=16,
            linewidth=1.6, color=color, zorder=3,
        )
    )


def gate(x_center, y_top, label, sub, color):
    """A teal/red gate card floating above the pipeline with a drop line."""
    ax.add_patch(
        FancyBboxPatch(
            (x_center - 15, y_top), 30, 9.5,
            boxstyle="round,pad=0.5,rounding_size=1.4",
            linewidth=1.4, edgecolor=color, facecolor="white", zorder=3,
        )
    )
    t1 = ax.text(x_center, y_top + 6.4, label, ha="center", va="center",
                 color=color, fontsize=10.5, fontweight="bold", zorder=5)
    t2 = ax.text(x_center, y_top + 2.6, sub, ha="center", va="center",
                 color=INK, fontsize=9.5, zorder=5)
    texts.extend([t1, t2])
    ax.add_patch(
        FancyArrowPatch((x_center, y_top), (x_center, y_top - 4.2),
                        arrowstyle="-|>", mutation_scale=13,
                        linewidth=1.5, color=color, zorder=3)
    )


# ---- pipeline stages -------------------------------------------------------
box(2, 22, 16, 34, [
    ("/ToUnicode 流", INK, 11.5, "bold"),
    ("N 个 ] 字符", GREY, 9.5, "normal"),
    ("（无合法映射）", GREY, 9.0, "normal"),
])
box(28, 58, 16, 34, [
    ("prepare_cm 整理", INK, 11.5, "bold"),
    ("strip · 6×replace · split(<)", GREY, 8.8, "normal"),
    ("逐段重建 · join · 3×replace", GREY, 8.8, "normal"),
    ("] → 换行：每个 ] 生一行", RED, 9.2, "bold"),
])
box(64, 84, 16, 34, [
    ("parse_cm", INK, 11.5, "bold"),
    ("按 \\n 切行", GREY, 9.5, "normal"),
    ("约 N 行的列表", GREY, 9.0, "normal"),
])
box(90, 124, 16, 34, [
    ("逐行解析", INK, 11.5, "bold"),
    ("bfchar / bfrange", GREY, 9.5, "normal"),
    ("映射 ≤ 100,000 条", GREY, 9.0, "bold"),
    ("（既有 _check_mapping_size）", GREY, 8.2, "normal"),
])

arrow(22, 28, 25)
arrow(58, 64, 25)
arrow(84, 90, 25)

# ---- gates -----------------------------------------------------------------
gate(43, 40.5, "#4613（7.3.1）", "结构项估算 ≤ 200,064，先估后做", TEAL)
gate(107, 40.5, "#4531（7.2.0）", "逐行 split 按剩余配额 maxsplit", TEAL)

# red bracket under prepare_cm: unbounded before 7.3.1
ax.add_patch(plt.Rectangle((28, 12.5), 30, 1.6, color=RED, zorder=3))
t = ax.text(43, 8.6, "7.3.1 之前：这一段整理没有任何上限", ha="center", va="center",
            color=RED, fontsize=10, fontweight="bold", zorder=5)
texts.append(t)
t = ax.text(43, 4.4, "400 万个 ]  →  290 MB / 3.3 秒 / 映射表 0 条", ha="center", va="center",
            color=GREY, fontsize=9.2, zorder=5)
texts.append(t)

ax.set_title("「限额落在展开之前」：/ToUnicode 的整理流程与两道闸",
             fontsize=13.5, fontweight="bold", color=INK, pad=14)

fig.tight_layout(rect=(0, 0, 1, 0.97))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig1_prepare.png")
fig.savefig(out, facecolor="white", bbox_inches="tight")
print("saved:", out)

# ---- self-check: text boxes must not overlap and must stay in figure -------
fig.canvas.draw()
renderer = fig.canvas.get_renderer()
fig_bbox = fig.bbox
extents = []
for t in texts:
    bb = t.get_window_extent(renderer=renderer)
    extents.append((t.get_text()[:18], bb))
    if not (fig_bbox.x0 <= bb.x0 and bb.x1 <= fig_bbox.x1
            and fig_bbox.y0 <= bb.y0 and bb.y1 <= fig_bbox.y1):
        print("OUT OF FIGURE:", t.get_text()[:30])

overlaps = 0
for i in range(len(extents)):
    for j in range(i + 1, len(extents)):
        a, b = extents[i][1], extents[j][1]
        if a.overlaps(b):
            overlaps += 1
            print("OVERLAP:", extents[i][0], "<->", extents[j][0])
print("text boxes:", len(extents), "overlaps:", overlaps)