"""重绘《setx 报了成功，当前窗口却看不到》一文的配图。

fig1_three_layers.png：注册表与进程树的对照。左列是注册表这本账——setx 写进
User 层（HKCU\\Environment），值在那里；Machine 层只有 setx /M 才写。右列是进
程树——每个进程一块内存里的环境块：旧窗口的块是启动时拍的快照，里面没有新变量；
它的子进程（cmd、旧窗口里的新标签）继承旧快照，也没有；从 explorer 新拉起的
窗口取新快照，才有。底部的修法是实测过的一步：把注册表的值写进当前进程的
Process 层，当前窗口与子进程立刻看到。

依据：本机 5.1.26100.10248 与 7.6.11 的实测（probe-env.ps1 全输出、
probe-regtype.ps1），见 .yan/环境变量_setx/记录.md 与 runs/。
注意：msyh.ttc 没有 U+2713/U+2717 字形（fontTools 查过 cmap），图里不用
✓/✗，用带颜色的「有 / 没有」。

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
RED, RED_TINT = "#ad5144", "#f2e4e0"
GREEN, GREEN_TINT = "#3d7a63", "#e2ede7"
BG, TINT, WHITE = "#f6f5f0", "#eceff0", "#ffffff"

W, H = 1400, 1000

boxes: list[tuple[str, tuple]] = []
segs: list[tuple[float, float, float, float]] = []


def draw(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    def font_for(size, bold, mono):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        return ImageFont.truetype(str(path), size)

    def text(x, y, value, size=24, color=INK, bold=False, mono=False, anchor="lt", max_right=None):
        font = font_for(size, bold, mono)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, ("canvas-x", value, box)
        assert box[1] >= 0 and box[3] <= H, ("canvas-y", value, box)
        if max_right is not None:
            assert box[2] <= max_right, ("cell-overflow", value, box, max_right)
        if with_text:
            for prev, pbox in boxes:
                overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                           and min(box[3], pbox[3]) > max(box[1], pbox[1]))
                assert not overlap, ("text-overlap", value, prev)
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

    def panel(x0, x1, y0, y1, bar):
        d.rectangle([x0, y0, x1, y1], fill=WHITE, outline=LINE)
        if bar is not None:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    def tint_panel(x0, x1, y0, y1, fill, bar):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    # ---- 抬头 ----
    text(60, 40, "setx 写进了注册表，当前窗口为什么看不到", 40, INK, bold=True)
    text(60, 102, "环境块是进程创建时复制的快照；setx 只写注册表，不碰任何已在运行的块。", 21, MUTED)

    # ---- 列头 ----
    text(60, 150, "注册表 · 持久的账", 20, INK, bold=True)
    text(680, 150, "进程树 · 每个进程一块内存", 20, INK, bold=True)

    # ---- 左列：setx → User 层；Machine 层 ----
    panel(60, 600, 180, 284, INK)
    text(86, 198, "setx YAN_PROBE_SETX_51 from-setx", 21, INK, bold=True, mono=True, max_right=580)
    text(86, 236, "成功: 指定的值已得到保存。 (exit=0)", 17, MUTED, max_right=580)

    line([(330, 284), (330, 322)], head=True)
    text(348, 292, "只写注册表", 16, MUTED)

    tint_panel(60, 600, 322, 452, GREEN_TINT, GREEN)
    text(86, 340, "User 层 · HKCU\\Environment", 22, INK, bold=True, max_right=580)
    text(86, 378, "YAN_PROBE_SETX_51 = from-setx", 19, GREEN, bold=True, mono=True, max_right=580)
    text(86, 414, "值在这里 · setx、.NET API、系统属性都写这里", 16, MUTED, max_right=580)

    panel(60, 600, 486, 604, MUTED)
    text(86, 504, "Machine 层 · HKLM（系统级）", 21, INK, bold=True, max_right=580)
    text(86, 540, "…\\CurrentControlSet\\Control\\Session Manager\\Environment", 14, MUTED, mono=True, max_right=580)
    text(86, 572, "setx /M 写这里 · 要管理员 · 影响所有用户", 16, MUTED, max_right=580)

    text(60, 636, "第三本账（Process 层）在每个进程的内存里——看右边的进程树 →", 16, MUTED)

    # ---- 右列：explorer → 旧窗口 / 新窗口；旧窗口 → cmd 子进程 ----
    panel(880, 1200, 180, 268, INK)
    text(902, 198, "explorer · 常驻进程", 20, INK, bold=True, max_right=1180)
    text(902, 232, "开始菜单的新窗口由它拉起", 16, MUTED, max_right=1180)

    line([(940, 268), (940, 304), (840, 304), (840, 340)], head=True)
    line([(1140, 268), (1140, 304), (1180, 304), (1180, 340)], head=True)

    tint_panel(680, 1000, 340, 498, RED_TINT, RED)
    text(702, 358, "powershell 窗口 · 已开着", 20, INK, bold=True, max_right=980)
    text(702, 394, "环境块 = 启动时的快照", 19, INK, max_right=980)
    text(702, 428, "生在 setx 之前", 16, MUTED, max_right=980)
    text(702, 458, "Get-ChildItem Env: 没有它", 16, RED, max_right=980)

    tint_panel(1020, 1340, 340, 498, GREEN_TINT, GREEN)
    text(1042, 358, "新终端窗口 · 新拉起", 20, INK, bold=True, max_right=1320)
    text(1042, 394, "新进程取新快照", 19, INK, max_right=1320)
    text(1042, 428, "生在 setx 之后 · 有它", 16, GREEN, max_right=1320)
    text(1042, 454, "文档：available in future", 14, MUTED, max_right=1320)
    text(1042, 474, "command windows", 14, MUTED, max_right=1320)

    line([(840, 498), (840, 556)], head=True)
    text(856, 514, "子进程继承父块", 15, MUTED)

    tint_panel(680, 1000, 556, 684, RED_TINT, RED)
    text(702, 574, "cmd 子进程 · 新标签同理", 20, INK, bold=True, max_right=980)
    text(702, 610, "打出 [%YAN_PROBE_SETX_51%] 字面量", 15, INK, max_right=980)
    text(702, 642, "python os.environ 也 ABSENT（实测）", 15, MUTED, max_right=980)

    # ---- 底部：修法（实测）----
    tint_panel(60, 1340, 724, 852, GREEN_TINT, GREEN)
    text(86, 742, "修法 · 把注册表的值写进当前进程的 Process 层（实测）", 21, INK, bold=True, max_right=1320)
    text(86, 780, "[Environment]::SetEnvironmentVariable('X', [Environment]::GetEnvironmentVariable('X','User'), 'Process')", 15, INK, mono=True, max_right=1320)
    text(86, 814, "写完 Env-Drive=[True]，子 cmd 马上打出 [from-setx]——子进程看到的永远是父进程的块", 16, MUTED, max_right=1320)

    # ---- 底部判据 ----
    line([(60, 900), (1340, 900)], color=LINE, width=2)
    text(60, 916, "reg query HKCU\\Environment /v 名字 查注册表这本账；Get-ChildItem Env:名字 查当前进程这本账。", 18, MUTED)
    text(60, 948, "前者有、后者没有——不是 setx 失败，是这个窗口生在了变量之前。", 18, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    # 几何自查：线不穿字、字不出格
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_three_layers.png"
    im.save(out)

    # 经验自查：把文字藏掉重渲染，数每个文字框里的深色像素——有像素说明线穿过了字
    plain = draw(with_text=False)
    px = plain.load()
    worst = 0
    for value, (b0, b1, b2, b3) in boxes:
        dark = 0
        for yy in range(max(0, int(b1)), min(H, int(b3) + 1)):
            for xx in range(max(0, int(b0)), min(W, int(b2) + 1)):
                r, g, bl = px[xx, yy][:3]
                if 0.299 * r + 0.587 * g + 0.114 * bl < 140:
                    dark += 1
        worst = max(worst, dark)
        assert dark == 0, ("text-box-has-ink-without-text", value, dark)

    print(out, "text-boxes:", len(boxes), "max-dark-without-text:", worst)
    return out


if __name__ == "__main__":
    main()
