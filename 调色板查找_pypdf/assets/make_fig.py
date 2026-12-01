"""Draw the two lookups that turn one /Indexed base into P and 0.

Rendered at 1200x820, light background, red for the failing path.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

FONT = "Microsoft YaHei"
plt.rcParams["font.family"] = FONT
plt.rcParams["axes.unicode_minus"] = False

INK = "#1d1d1f"
MUTED = "#6b6b70"
LINE = "#b9b9b4"
FILL = "#ffffff"
RED = "#b23a2e"
RED_FILL = "#fdf3f1"
TEAL = "#1f7a6b"

fig, ax = plt.subplots(figsize=(12, 8.2), dpi=150)
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis("off")
fig.patch.set_facecolor("#faf9f6")


def box(x0: float, y0: float, x1: float, y1: float, *, edge: str = LINE,
        fill: str = FILL, width: float = 1.0) -> None:
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle="round,pad=0.35,rounding_size=0.9",
        linewidth=width, edgecolor=edge, facecolor=fill, zorder=2,
    ))


def text(x: float, y: float, value: str, *, size: float = 10.5,
         color: str = INK, weight: str = "normal", ha: str = "center") -> None:
    ax.text(x, y, value, fontsize=size, color=color, fontweight=weight,
            ha=ha, va="center", zorder=3, linespacing=1.55)


def arrow(x0: float, y0: float, x1: float, y1: float, *, color: str = MUTED) -> None:
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2,
                                shrinkA=2, shrinkB=2), zorder=1)


# Row 1: the colour space as written in the file.
box(17, 82, 83, 97)
text(50, 92.6, "/ColorSpace [/Indexed", size=10.2)
text(50, 88.2, "base = /SomethingUnknown, hival = 999, lookup = <00FF>]", size=10.2)

# Row 2: the two lookups.
arrow(44, 83, 26, 79.5)
arrow(56, 83, 74, 79.5)

box(4, 59.3, 46, 79)
text(25, 75.8, "算图像模式", size=11, weight="bold")
text(25, 71.2, "_get_mode_and_invert_color()", size=9.6, color=MUTED)
text(25, 66.6, "分量数 2 → mode_values[2] = P", size=10.2)
text(25, 62.0, "img.mode = P", size=10.2)

box(54, 59.3, 96, 79)
text(75, 75.8, "算 nb", size=11, weight="bold")
text(75, 71.2, "_handle_flate()", size=9.6, color=MUTED)
text(75, 66.6, "分量数 0 → mode_values[0] = 1", size=10.2)
text(75, 62.0, "nb = 0", size=10.2)

# Row 3: truncation.
arrow(25, 59.3, 44, 55.5)
arrow(75, 59.3, 56, 55.5)
box(24, 44, 76, 55.5)
text(50, 51.6, "hival 超限，先改成 255", size=10.5)
text(50, 47.4, "lookup[: (255 + 1) × 0] → 空字节串", size=10.5)

# Row 4: the check.
arrow(50, 44, 50, 39.5)
box(24, 29, 76, 39.5)
text(50, 35.6, "if len(lookup) != (hival + 1) * nb", size=10.5)
text(50, 31.6, "0 != 0 → 检查通过", size=10.5)

# Row 5: the failure.
arrow(50, 29, 50, 24.5, color=RED)
box(20, 9.2, 80, 24.5, edge=RED, fill=RED_FILL, width=1.4)
text(50, 20.0, "图已被 convert(\"\") 转成 RGB", size=10.5, color=RED)
text(50, 16.0, "putpalette(b\"\") → ValueError: illegal image mode", size=10.5, color=RED)
text(50, 11.6, "7.1.1 没有截断，2 != 0 为真，查找表被丢掉，图照常读出", size=9.4, color=MUTED)

# Footnote: the fix.
text(50, 5.2, "#4558：nb == 0 时跳过 putpalette，图保持 RGB 输出", size=10.2, color=TEAL)

fig.savefig("indexed-lookup.png", bbox_inches="tight", facecolor=fig.get_facecolor())
print("wrote indexed-lookup.png")





