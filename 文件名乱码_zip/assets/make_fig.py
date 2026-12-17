"""重绘《zip 解压乱码》一文的配图。

fig1_flag_branch.png：zip 文件名的分水岭。顶部是「条目里的文件名 = 一串字节 +
一个 16 位通用标志位」。中间读 bit 11（EFS）。左路（绿）：置位 → 文件名是 UTF-8，
规范硬约定，五家工具全解对。右路：未置位 → 文件名是裸字节，规范不强制编码，
三家各按自己的默认表解——系统代码页（GBK/936）、UTF-8（.NET Core）、CP437
（Python，规范默认）。底部判据：乱码不是包坏了，是「标志位 + 各家解码表」的组合。

图里不写具体乱码串（「涓枃鏂囦欢」含私用区 U+E15F，msyh 无字形），乱码实例
留给正文表格；本图只承载「谁按哪张表解」的决策结构。✓/✗ 用色块与文字代替
（msyh.ttc 无 U+2713/U+2717 字形）。

依据：本机实测矩阵见 .yan/文件名乱码_zip/记录.md（probe-zip-build.py /
probe-zip-extract.ps1 / probe-zip-python.py 的输出）。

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

W, H = 1400, 1080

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
    text(60, 38, "zip 文件名乱码：分水岭是那个标志位", 40, INK, bold=True)
    text(60, 98, "乱码不是压缩包坏了——是文件名的一串字节，被一张特定的解码表读了出来。", 21, MUTED)

    # ---- 顶部：条目里的文件名 = 字节 + 标志位 ----
    panel(60, 1340, 140, 268, INK)
    text(86, 160, "zip 条目里的文件名", 22, INK, bold=True)
    text(86, 198, "e4 b8 ad e6 96 87 e6 96 87 e4 bb b6", 21, INK, mono=True, max_right=760)
    text(86, 232, "「中文文件」的 UTF-8 编码；旁边还有一个 16 位通用标志位（general purpose flag）", 16, MUTED, max_right=1320)

    # ---- 中间：读 bit 11 ----
    line([(700, 268), (700, 300)], head=True)
    panel(470, 930, 300, 392, INK)
    text(700, 322, "读 bit 11（EFS 标志）", 23, INK, bold=True, anchor="mt")
    text(700, 358, "文件名到底是 UTF-8，还是一串裸字节？", 16, MUTED, anchor="mt", max_right=910)

    # ---- 左路：置位 → UTF-8 → 五家全对（绿）----
    line([(700, 392), (700, 414), (360, 414), (360, 440)], head=True)
    tint_panel(60, 660, 440, 820, GREEN_TINT, GREEN)
    text(86, 462, "bit 11 = 1（置位，0x0800）", 22, GREEN, bold=True, max_right=640)
    text(86, 500, "文件名是 UTF-8", 21, INK, bold=True, max_right=640)
    text(86, 536, "规范硬约定：置位则文件名 MUST 是 UTF-8。", 16, MUTED, max_right=640)
    text(86, 566, "——PKWARE APPNOTE 对 bit 11 的原话", 14, MUTED, max_right=640)
    text(86, 602, "这是规范唯一真正起作用的地方。", 16, MUTED, max_right=640)
    text(86, 634, "资源管理器 / tar / Expand-Archive 5.1 与 7 /", 16, INK, max_right=640)
    text(86, 660, "Python：五家工具全解对，没有例外。", 16, INK, max_right=640)
    text(86, 696, "矩阵里唯一五家全对的包：utf8-flag", 15, MUTED, max_right=640)
    text(86, 724, "（置了标志位，谁都解得对）", 15, GREEN, max_right=640)

    # ---- 左下：呼应正文矩阵 ----
    panel(60, 660, 848, 972, MUTED)
    text(86, 868, "矩阵里走右路的两个包（都未置位）：", 16, INK, bold=True, max_right=640)
    text(86, 902, "gbk-noflag（GBK 字节）· utf8-noflag（UTF-8 字节）", 15, MUTED, max_right=640)
    text(86, 934, "于是右路三家各按各的表解、各乱各的。", 15, MUTED, max_right=640)

    # ---- 右路：未置位 → 裸字节，各家各解 ----
    line([(700, 392), (700, 414), (1030, 414), (1030, 440)], head=True)
    panel(720, 1340, 440, 556, MUTED)
    text(746, 460, "bit 11 = 0（未置位）", 22, INK, bold=True, max_right=1320)
    text(746, 496, "文件名是裸字节——规范不强制编码，", 16, MUTED, max_right=1320)
    text(746, 520, "各家按自己的默认表去解。", 16, MUTED, max_right=1320)

    # 三家默认表（右列内竖排）
    line([(1030, 556), (1030, 580)], head=True)
    panel(720, 1340, 580, 700, INK)
    text(746, 598, "按系统代码页解（中文系统 = GBK/936）", 19, INK, bold=True, max_right=1320)
    text(746, 632, "资源管理器 · tar（libarchive）· .NET Framework（PS 5.1）", 15, MUTED, max_right=1320)
    text(746, 660, "拿系统代码页读裸字节：本机的包对得上，别家的成乱码", 15, MUTED, max_right=1320)

    line([(1030, 700), (1030, 716)], head=True)
    panel(720, 1340, 716, 836, INK)
    text(746, 734, "按 UTF-8 解，解不动的字节落 U+FFFD", 19, INK, bold=True, max_right=1320)
    text(746, 768, ".NET Core（PS 7）", 15, MUTED, max_right=1320)
    text(746, 796, "拿 UTF-8 读裸字节：Mac/Linux 的包对得上，GBK 字节成替换符", 15, MUTED, max_right=1320)

    line([(1030, 836), (1030, 852)], head=True)
    panel(720, 1340, 852, 972, INK)
    text(746, 870, "按 CP437 解（规范对无标志位文件名的默认）", 19, INK, bold=True, max_right=1320)
    text(746, 904, "Python zipfile", 15, MUTED, max_right=1320)
    text(746, 932, "严格按规范默认走：中文 Windows 打的包在它眼里全是天书", 15, MUTED, max_right=1320)

    # ---- 底部判据 ----
    line([(60, 1008), (1340, 1008)], color=LINE, width=2)
    text(60, 1024, "判据：乱码不是包坏了。读一下标志位，再看清工具拿哪张表解裸字节，", 18, MUTED)
    text(60, 1052, "乱码的来历就只有一种可能，修法与重解路径也就跟着定了。", 18, MUTED)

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

    out = HERE / "fig1_flag_branch.png"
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