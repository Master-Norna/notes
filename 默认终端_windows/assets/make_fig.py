"""重绘《所有终端变回 conhost 黑框》一文的配图。

fig1_delegation.png：默认终端的两级交接。conhost 先查 `DelegationConsole`
决定要不要交给 OpenConsole，OpenConsole 再查 `DelegationTerminal` 决定要不要
交给 WindowsTerminal；任一级不成立就停在那一级，窗口都还是 Win32+GDI 的黑框。

依据：microsoft/terminal 的 spec #492（Default Terminal）。两个值名与
两个落点的可见差异见正文与 .yan/默认终端_windows/记录.md。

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
BG = "#f6f5f0"
TINT = "#eceff0"
DARK = "#23282d"

W, H = 1400, 1040
M = 60
CHAIN_X = 340          # 竖链中心线
CHAIN_L, CHAIN_R = M, M + 560
LABEL_X = CHAIN_R + 30
CARD_X = 930           # 失败卡左缘

boxes: list[tuple[str, tuple]] = []
segs: list[tuple[float, float, float, float]] = []


def make() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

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
        d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def node(y0, y1, title, sub, accent=INK):
        """主链上的一个宿主盒子，左侧一条 5px 竖条。"""
        d.rectangle([CHAIN_L, y0, CHAIN_R, y1], fill="#ffffff", outline=LINE)
        d.rectangle([CHAIN_L, y0, CHAIN_L + 5, y1], fill=accent)
        text(CHAIN_L + 26, y0 + 16, title, 25, INK, bold=True, mono=True)
        text(CHAIN_L + 26, y0 + 54, sub, 20, MUTED)

    def gate(y):
        """交接判定点：竖线上的一个红点。"""
        d.ellipse([CHAIN_X - 7, y - 7, CHAIN_X + 7, y + 7], fill=RED, outline=BG, width=2)

    def line(pts, color=INK, width=2, head=False):
        d.line(pts, fill=color, width=width, joint="curve")
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            segs.append((x0, y0, x1, y1))
        if head:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            if x1 == x0:                     # 向下
                d.polygon([(x1, y1), (x1 - 7, y1 - 12), (x1 + 7, y1 - 12)], fill=color)
            elif x1 > x0:                    # 向右
                d.polygon([(x1, y1), (x1 - 12, y1 - 7), (x1 - 12, y1 + 7)], fill=color)

    def dark_window(x, y, w=100, h=72):
        """一个 conhost 风格的黑框：深色底 + 略浅的标题条。"""
        d.rectangle([x, y, x + w, y + h], fill=DARK, outline=DARK)
        d.rectangle([x, y, x + w, y + 16], fill="#3a4147")

    # ---- 抬头 ----
    text(M, 46, "默认终端要两级交接，断在哪一级就停在哪一级", 42, INK, bold=True)
    text(M, 112, "每次创建没有控制台的新进程，kernelbase.dll 先挂一个 conhost；"
                 "conhost 再看两个 CLSID 决定交不交出去。", 24, MUTED)
    text(M, 148, "两个值都在 HKCU\\Console\\%%Startup 下，是 COM 类的 CLSID，不是 exe 路径。",
         24, MUTED)

    # ---- 主链 ----
    d.rectangle([CHAIN_L, 226, CHAIN_R, 302], fill=TINT, outline=LINE)
    text(CHAIN_X, 264, "新进程，没有控制台", 23, INK, anchor="mm")

    line([(CHAIN_X, 302), (CHAIN_X, 350)], head=True)
    text(CHAIN_L + 24, 312, "kernelbase.dll 直接拉起", 20, MUTED)

    node(350, 446, "conhost.exe", "系统兜底宿主，永远在")

    line([(CHAIN_X, 446), (CHAIN_X, 590)])
    gate(534)
    text(LABEL_X, 462, "① DelegationConsole", 22, INK, bold=True)
    text(LABEL_X, 498, "无值或类找不到就停在这", 19, MUTED)

    line([(CHAIN_X + 7, 534), (CARD_X - 38, 534)], color=RED, width=2, head=True)
    dark_window(CARD_X, 498)
    text(CARD_X + 120, 502, "落回 conhost 的画法", 21, INK, bold=True)
    text(CARD_X + 120, 534, "和没装 WT 时一样", 20, MUTED)

    node(590, 686, "OpenConsole.exe", "替身控制台，跟 WT 包一起发")

    line([(CHAIN_X, 686), (CHAIN_X, 830)])
    gate(774)
    text(LABEL_X, 702, "② DelegationTerminal", 22, INK, bold=True)
    text(LABEL_X, 738, "无值或类找不到就停在这", 19, MUTED)

    line([(CHAIN_X + 7, 774), (CARD_X - 38, 774)], color=RED, width=2, head=True)
    dark_window(CARD_X, 738)
    text(CARD_X + 120, 742, "落回 OpenConsole 的画法", 21, INK, bold=True)
    text(CARD_X + 120, 774, "窗口看不出区别，得看进程树", 20, MUTED)

    node(830, 926, "WindowsTerminal.exe", "终端界面，ConPTY 在底下接")

    # ---- 底部：怎么从外面认出来 ----
    text(M, 966, "两个落点的窗口看相一样；判据在进程树——有 "
                 "WindowsTerminal.exe → OpenConsole.exe → 客户端，才算交出去了。", 22, MUTED)

    # ---- 几何自查：线不穿字、字不出界 ----
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line crosses text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_delegation.png"
    im.save(out)
    return out


if __name__ == "__main__":
    print(make())
