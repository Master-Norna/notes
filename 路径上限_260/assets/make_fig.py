"""重绘《Windows 路径 260 字符上限》一文的配图。

fig1_path_axis.png：路径长度的一道坎。左区（绿）是普通路径用得动的范围——0 到
259 字符；中间一堵墙是 MAX_PATH=260（含末尾空终止符，所以路径串本身只到 259）；
右区（红）是超限区，普通路径一律报「找不到」而非「太长」。超限区里画两条出路通道
通到约 32,767：① \\?\\ 前缀（python/.NET/PowerShell 认，cmd/git 不认）；② 注册表
LongPathsEnabled=1 且应用清单带 longPathAware（系统级正路，两个条件同时满足）。
底部判据：「No such file or directory」不一定是文件没了，也可能是路径越过了 259。

图只承载「259/260 边界 + 两条出路」的空间结构；六工具矩阵留给正文表格。
✓/✗ 用色块与文字代替（msyh.ttc 无 U+2713/U+2717 字形）。

依据：本机 LongPathsEnabled=0 实测，见 .yan/路径上限_260/记录.md
（probe-maxpath.ps1 的输出）；机制引微软 maximum-file-path-limitation 文档。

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

W, H = 1400, 720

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
            if y1 > y0:
                d.polygon([(x1, y1), (x1 - 7, y1 - 12), (x1 + 7, y1 - 12)], fill=color)
            elif x1 > x0:
                d.polygon([(x1, y1), (x1 - 12, y1 - 7), (x1 - 12, y1 + 7)], fill=color)

    def panel(x0, x1, y0, y1, bar):
        d.rectangle([x0, y0, x1, y1], fill=WHITE, outline=LINE)
        if bar is not None:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    def tint_panel(x0, x1, y0, y1, fill, bar):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        if bar is not None:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    # ---- 抬头 ----
    text(60, 36, "路径越过 259，多数工具只报「找不到」，不报「太长」", 38, INK, bold=True)
    text(60, 94, "MAX_PATH = 260 含末尾空终止符，普通路径实际只用到 259；超限不是文件丢了，是长度越了界。", 20, MUTED)

    # ---- 左区：普通路径可用（0 → 259）----
    tint_panel(80, 600, 170, 470, GREEN_TINT, GREEN)
    text(106, 196, "普通路径 · 读得到", 22, GREEN, bold=True, max_right=580)
    text(106, 250, "0 → 259 字符", 30, INK, bold=True, max_right=580)
    text(106, 316, "260 里含着末尾的空终止符，", 16, MUTED, max_right=580)
    text(106, 344, "所以路径串本身最多 259。", 16, MUTED, max_right=580)
    text(106, 404, "读、写、删都正常。", 16, GREEN, max_right=580)

    # ---- 中间的墙：259 | 260 ----
    d.rectangle([596, 168, 604, 472], fill=INK)
    text(600, 126, "259 通  |  260 断", 20, INK, bold=True, anchor="mt")
    text(600, 498, "MAX_PATH = 260", 15, MUTED, anchor="mt")

    # ---- 右区：超限（普通路径报「找不到」）----
    tint_panel(604, 1320, 170, 470, RED_TINT, RED)
    text(630, 190, "超限 · 普通路径只报「找不到」", 22, RED, bold=True, max_right=1300)

    # 出路通道 A：\\?\ 前缀
    text(630, 242, "出路 A · \\\\?\\ 前缀", 18, INK, bold=True, max_right=1300)
    text(630, 272, "上限约 32,767 · python / .NET / PowerShell 认，cmd / git 不认", 14, MUTED, max_right=1300)
    line([(630, 306), (1250, 306)], color=GREEN, width=4, head=True)

    # 出路通道 B：注册表开关
    text(630, 344, "出路 B · 注册表开关", 18, INK, bold=True, max_right=1300)
    text(630, 374, "LongPathsEnabled=1 且应用带 longPathAware · 系统级正路，两条件同时满足", 14, MUTED, max_right=1300)
    line([(630, 408), (1250, 408)], color=GREEN, width=4, head=True)

    text(630, 436, "超限路径确实存在时，多数工具说「找不到路径」——报的是长度，词却误导人。", 14, MUTED, max_right=1300)

    # ---- 底部判据 ----
    line([(60, 560), (1340, 560)], color=LINE, width=2)
    text(60, 578, "判据：「No such file or directory」不一定是文件没了——在 Windows 上它更常意味着", 18, MUTED)
    text(60, 606, "路径越过了 259 这道坎。再撞上这种「找不到」，先数字符，再找文件。", 18, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_path_axis.png"
    im.save(out)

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