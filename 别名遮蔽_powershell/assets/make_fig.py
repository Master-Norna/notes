"""重绘《curl -sS 在 PowerShell 5.1 报参数错误》一文的配图。

fig1_resolution.png：一个命令名要过四层——Alias、Function、Cmdlet、
Application——最先命中的一层说话，后面的层不再查。5.1 的 curl 停在第一层
（Alias -> Invoke-WebRequest），连用户定义的函数也盖不住；7 没有这个别名，
一路落到 Application 的 curl.exe。

依据：本机 5.1.26100.9818 与 7.6.10 的实测（Get-Command、Get-Command -All、
function curl、Remove-Item Alias:curl），见 .yan/别名遮蔽_powershell/记录.md。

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
WHITE = "#ffffff"

W, H = 1400, 892
M = 60
LABEL_L, LABEL_R = 60, 246
COL1_L, COL1_R = 262, 800          # 5.1 面板
COL2_L, COL2_R = 822, 1360         # 7 面板
ROW_Y, ROW_H, ROW_GAP = 240, 118, 14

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

    def line(pts, color=INK, width=2, head=False):
        d.line(pts, fill=color, width=width, joint="curve")
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            segs.append((x0, y0, x1, y1))
        if head:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            if y1 > y0:                       # 向下
                d.polygon([(x1, y1), (x1 - 7, y1 - 12), (x1 + 7, y1 - 12)], fill=color)
            elif x1 > x0:                     # 向右
                d.polygon([(x1, y1), (x1 - 12, y1 - 7), (x1 - 12, y1 + 7)], fill=color)

    def cell(x0, x1, y0, y1, cmd, note, hit):
        """一格里两种状态：命中（白底、朱条、深字）与轮不到（灰底、浅字）。"""
        d.rectangle([x0, y0, x1, y1], fill=WHITE if hit else TINT, outline=LINE)
        d.rectangle([x0, y0, x0 + 5, y1], fill=RED if hit else "#b9c2c2")
        tx = x0 + 26
        b = text(tx, y0 + 26, cmd, 22, INK if hit else MUTED, bold=hit, mono=True)
        assert b[2] <= x1 - 79, ("cmd overflows cell", cmd, b, x1)
        b = text(tx, y0 + 68, note, 19, MUTED)
        assert b[2] <= x1 - 14, ("note overflows cell", note, b, x1)

    # ---- 抬头 ----
    text(M, 44, "一个名字要过四层，最先命中的一层说话", 40, INK, bold=True)
    text(M, 106, "PowerShell 解析命令名的顺序是 Alias、Function、Cmdlet、Application；"
                 "命中即停，后面的层不再查。", 23, MUTED)
    text(M, 142, "两版的差别不在 curl.exe 在不在，而在第一层有没有 curl 这个别名。", 23, MUTED)

    # ---- 列头 ----
    text(COL1_L + 2, 204, "Windows PowerShell 5.1 · Desktop", 26, INK, bold=True)
    text(COL2_L + 2, 204, "PowerShell 7.6 · Core", 26, INK, bold=True)

    # ---- 四层标签，左边一条顺序轴 ----
    rows = [
        ("① Alias", "别名，引擎初始化时建"),
        ("② Function", "函数，会话里定义的"),
        ("③ Cmdlet", "内置命令"),
        ("④ Application", "PATH 里的程序"),
    ]
    ys = [ROW_Y + i * (ROW_H + ROW_GAP) for i in range(4)]
    for (name, sub), y in zip(rows, ys):
        text(LABEL_L, y + 24, name, 24, INK, bold=True)
        text(LABEL_L, y + 64, sub, 17, MUTED)

    axis_x = 28
    line([(axis_x, ys[0] + 8), (axis_x, ys[-1] + ROW_H - 6)], color="#b9c2c2", width=2, head=True)
    text(axis_x + 4, ys[0] - 26, "先", 16, MUTED)
    text(axis_x + 4, ys[-1] + ROW_H + 6, "后", 16, MUTED)

    # ---- 5.1 一列 ----
    cell(COL1_L, COL1_R, ys[0], ys[0] + ROW_H,
         "curl -> Invoke-WebRequest", "命中，停在这里：-sS 交给 Invoke-WebRequest 绑定", True)
    cell(COL1_L, COL1_R, ys[1], ys[1] + ROW_H,
         "function curl { \"function wins\" }", "定义了也到不了：① 先命中，函数排在它后面", False)
    cell(COL1_L, COL1_R, ys[2], ys[2] + ROW_H,
         "(none)", "没有同名的 cmdlet", False)
    cell(COL1_L, COL1_R, ys[3], ys[3] + ROW_H,
         r"C:\Windows\System32\curl.exe", "程序就在 PATH 里，但 ① 先命中，轮不到它", False)

    # ---- 7 一列 ----
    cell(COL2_L, COL2_R, ys[0], ys[0] + ROW_H,
         "(none)", "7 不再提供 curl 与 wget 两个别名", False)
    cell(COL2_L, COL2_R, ys[1], ys[1] + ROW_H,
         "function curl { \"function wins\" }", "定义了才停这里，输出 function wins", False)
    cell(COL2_L, COL2_R, ys[2], ys[2] + ROW_H,
         "(none)", "没有同名的 cmdlet", False)
    cell(COL2_L, COL2_R, ys[3], ys[3] + ROW_H,
         r"C:\Windows\System32\curl.exe", "命中：-sS 由 curl.exe 自己读", True)

    # ---- 命中格的「停」标 ----
    def stop_tag(x_right, y):
        d.rectangle([x_right - 66, y + 18, x_right - 20, y + 50], fill=RED)
        text(x_right - 43, y + 34, "停", 18, WHITE, bold=True, anchor="mm")

    stop_tag(COL1_R - 18, ys[0])
    stop_tag(COL2_R - 18, ys[3])

    # ---- 底部判据 ----
    line([(M, 806), (W - M, 806)], color=LINE, width=2)
    text(M, 822, "Get-Command curl 只报最先命中的那一格；Get-Command -All curl 才列出全部 ——", 21, MUTED)
    text(M, 854, "5.1 是 Alias 与 Application 两条，7 只有 Application。删掉 ① 的别名，5.1 的 curl 也落到 curl.exe。",
         21, MUTED)

    # ---- 几何自查：线不穿字、字不出格 ----
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line crosses text", value, (x0, y0, x1, y1))
    for value, (b0, b1, b2, b3) in boxes:
        assert b0 >= 0 and b2 <= W, ("out of canvas", value, (b0, b1, b2, b3))

    out = HERE / "fig1_resolution.png"
    im.save(out)
    return out


if __name__ == "__main__":
    print(make())
