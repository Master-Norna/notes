# -*- coding: utf-8 -*-
"""《多开的半个单位》配图：tx − str_widths 的实测分布与 #4664 的窗口。

数据：probe_td_diff.py 在 head 28ef7ad2 上跑 type3_repro.pdf 的输出
（runs/td-diff-head.txt）——82 次 Td 里 76 次被新条件命中，
tx − str_widths 共七个取值。

在本目录运行：python make_fig.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch  # noqa: E402

HERE = Path(__file__).resolve().parent

plt.rcParams["font.family"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

INK, MUTED = "#202c33", "#59676e"
RED, RED_TINT = "#ad5144", "#f2e4e0"
GREEN, GREEN_TINT = "#3d7a63", "#e2ede7"
BG = "#f6f5f0"

# 附件里 76 次命中的 tx − str_widths（三位小数，来自 runs/td-diff-head.txt）
HITS = [(0.001, 4), (0.166, 6), (0.167, 1), (0.332, 31), (0.334, 9), (0.415, 10), (0.500, 15)]

W, H = 1400, 640


def build():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.075, 0.175, 0.895, 0.63])
    ax.set_facecolor(BG)

    ax.axvspan(0, 0.5, color=GREEN_TINT, zorder=0)
    ax.axvspan(0.5, 1.0, color=RED_TINT, zorder=0)

    for x, n in HITS:
        ax.vlines(x, 0, n, color=GREEN if x < 0.5 else RED, linewidth=2.4, zorder=3)
        ax.plot([x], [n], marker="o", markersize=4.5,
                color=GREEN if x < 0.5 else RED, zorder=4)

    ax.set_xlim(-0.02, 1.06)
    ax.set_ylim(0, 40)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticks([0, 10, 20, 30])
    ax.tick_params(colors=MUTED, labelsize=13)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(INK)
    ax.set_xlabel("tx − str_widths（文字空间单位）", fontsize=15, color=INK, labelpad=8)
    ax.set_ylabel("命中的 Td 次数", fontsize=14, color=MUTED, labelpad=8)

    # 顶部括线：窗口 [0, 1]
    arrow = FancyArrowPatch((0.012, 37.5), (0.988, 37.5), arrowstyle="<->",
                            mutation_scale=16, linewidth=1.6, color=INK, zorder=5)
    ax.add_patch(arrow)
    ax.text(0.5, 38.6, "#4664 的窗口：0 < tx − str_widths < 1",
            ha="center", va="bottom", fontsize=14, color=INK)

    # 两段色块的注记
    ax.text(0.25, 34.2, "取整误差：附件全在 ≤ 0.5", ha="center", va="bottom",
            fontsize=13, color=GREEN)
    ax.text(0.75, 34.2, "多出的半个单位：base 会当成词间隙", ha="center", va="bottom",
            fontsize=13, color=RED)

    # 0.5 那条线 + 合成例
    ax.axvline(0.5, color=MUTED, linewidth=1.2, linestyle=(0, (4, 3)), zorder=2)
    ax.text(0.55, 22.0, "合成例：advance 0.5、Td 1 → 0.5 em 空隙（base A A / head AA）",
            fontsize=12.5, color=INK)
    ax.annotate("", xy=(0.5, 16.8), xytext=(0.57, 21.2),
                arrowprops=dict(arrowstyle="->", color=MUTED, linewidth=1.4))

    # 关键柱标数
    ax.text(0.332, 32.2, "31 次", ha="center", va="bottom", fontsize=12, color=GREEN)
    ax.text(0.515, 15.6, "15 次", ha="left", va="bottom", fontsize=12, color=RED)

    fig.text(0.075, 0.925, "窗口开到 1 个单位，附件里的误差只到 0.5",
             fontsize=23, fontweight="bold", color=INK)
    fig.text(0.075, 0.885,
             "type3_repro.pdf 里 76 次被 #4664 新条件命中的 Td：柱高是次数，横轴是 tx − str_widths",
             fontsize=13, color=MUTED)
    return fig, ax


def check(fig, ax):
    """文字不出画布、互不重叠。"""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    boxes = []
    for t in fig.texts + ax.texts + [ax.xaxis.label, ax.yaxis.label] + ax.get_xticklabels() + ax.get_yticklabels():
        if not t.get_text():
            continue
        bb = t.get_window_extent(r)
        boxes.append((t.get_text(), bb))
    for name, bb in boxes:
        assert bb.x0 >= 0 and bb.y0 >= 0 and bb.x1 <= W and bb.y1 <= H, ("canvas", name, bb)
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            hit = min(a.x1, b.x1) - max(a.x0, b.x0) > 2 and min(a.y1, b.y1) - max(a.y0, b.y0) > 2
            assert not hit, ("text-overlap", boxes[i][0], boxes[j][0])
    print("text boxes:", len(boxes), "no overlap, in canvas")


def main() -> Path:
    fig, ax = build()
    check(fig, ax)
    out = HERE / "fig1_window.png"
    fig.savefig(out, dpi=100, facecolor=BG)
    print(out)
    return out


if __name__ == "__main__":
    main()
