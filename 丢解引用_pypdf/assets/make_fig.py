"""重绘《少了一次解引用》一文的配图。

fig1_dereference_paths.png：trailer 里的 /Size 存的是间接引用（4 0 R，指向对象 4，本体是整数 3）。三条取法落在不同的格上：base 的 [] 经 __getitem__
调 .get_object() 顺着箭头取到本体 3；旧 head 的 .get() 是 dict.get，把
IndirectObject 本体原样交给防护比较，抛 TypeError；新 head 入口不变，取到
后先解引用再判型，非整数归 0，十一种形状全过。图对应正文表格的三列。
左下角附注 cast(int, ...) 只给类型检查看，运行时原样放行。

依据：E:\\Open-sourse\\pypdf 三棵工作树（wt/base-2a69、wt/r3-4651、
wt/r4-4651-new）× 11 形状探针，见 .yan/丢解引用_pypdf/记录.md。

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

W, H = 1400, 848

# 左列（对象图）与右列（三条路）
LL, LR = 60, 560          # 左面板左右
VL, VR = 620, 1040        # 右列面板左右（机制）
CL, CR = 1060, 1340       # 右列结果格左右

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
    text(60, 44, "同一个 /Size 4 0 R：三条路，取出来的不是同一个东西", 40, INK, bold=True)
    text(60, 106, "解引用就是顺着箭头找到对象本体；.get() 不解，把箭头本身交给了比较。", 22, MUTED)

    # ---- 左列：PDF 里存的是什么 ----
    panel(LL, LR, 160, 340, None)
    text(LL + 26, 176, "PDF 文件里的 trailer", 22, INK, bold=True)
    text(LL + 26, 212, r"/Size 4 0 R", 26, INK, bold=True, mono=True)
    text(LL + 26, 250, "存的是引用，不是数字：指向对象 4", 19, MUTED, max_right=LR - 14)
    line([(LL + 310, 340), (LL + 310, 372)], head=True)
    text(LL + 326, 344, "间接引用", 17, MUTED)

    tint_panel(LL, LR, 372, 486, TINT, MUTED)
    text(LL + 26, 388, "对象 4 的本体", 22, INK, bold=True)
    text(LL + 26, 424, r"3", 26, GREEN, bold=True, mono=True)
    text(LL + 120, 430, "（一个整数）", 19, MUTED)

    # 左下附注：cast 遮住了什么
    panel(LL, LR, 530, 640, INK)
    text(LL + 26, 548, r"cast(int, ...) 只给类型检查看", 21, INK, bold=True, max_right=LR - 14)
    text(LL + 26, 584, "运行时原样放行，IndirectObject", 18, MUTED, max_right=LR - 14)
    text(LL + 26, 612, "一路混进比较里", 18, MUTED, max_right=LR - 14)

    # ---- 右列：三条路 ----
    def row(y0, bar, title, expr, m2, value, value_color, note,
            chip, chip_fill, chip_bar, chip_line2, chip_note, fill):
        tint_panel(VL, VR, y0, y0 + 150, fill, bar)
        text(VL + 26, y0 + 14, title, 21, INK, bold=True, max_right=VR - 14)
        text(VL + 26, y0 + 50, expr, 19, INK, mono=True, max_right=VR - 14)
        text(VL + 26, y0 + 82, m2, 17, MUTED, max_right=VR - 14)
        b = text(VL + 26, y0 + 116, "拿到 ", 17, MUTED)
        b2 = text(b[2] + 8, y0 + 114, value, 19, value_color, bold=True, mono=True,
                  max_right=VR - 14)
        if note:
            text(b2[2] + 12, y0 + 117, note, 16, MUTED, max_right=VR - 14)
        tint_panel(CL, CR, y0, y0 + 150, chip_fill, chip_bar)
        cx = (CL + CR) // 2
        text(cx, y0 + 42, chip, 22, chip_bar, bold=True, anchor="mt", max_right=CR - 14)
        text(cx, y0 + 84, chip_line2, 16, INK, anchor="mt", max_right=CR - 14)
        text(cx, y0 + 114, chip_note, 15, MUTED, anchor="mt", max_right=CR - 14)

    row(160, INK, "base · 下标取值",
        r'reader.trailer["/Size"]',
        "__getitem__ 调 .get_object()，顺着箭头走",
        "3", GREEN, "本体",
        "OK", GREEN_TINT, GREEN, "克隆、写回都成功",
        "缺键时抛 KeyError", WHITE)

    row(340, RED, "旧 head · .get()",
        r'reader.trailer.get("/Size", 0)',
        "dict.get 原样返回，不解引用",
        "IndirectObject(4 0 R)", RED, "箭头本身",
        "TypeError", RED_TINT, RED, "防护比较当场崩",
        "base 能克隆的，PR 反而不行", WHITE)

    row(520, GREEN, "新 head · 先解引用再判型",
        r'reader.trailer.get("/Size", 0)',
        "取到后先解引用，再判型",
        "3", GREEN, "非整数归 0",
        "OK", GREEN_TINT, GREEN, "十一种形状全过",
        "缺键走默认 0", WHITE)

    # ---- 底部判据 ----
    line([(60, 724), (W - 60, 724)], color=LINE, width=2)
    text(60, 744, "防护检查 len(self._objects) > trailer_size 要的是整数：", 21, MUTED)
    text(60, 776, "base 顺着箭头取到本体，旧 head 把箭头交给比较，新 head 解引用后判型兜底。", 21, MUTED)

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

    out = HERE / "fig1_dereference_paths.png"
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