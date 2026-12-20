"""重绘《多解了一次引用》一文的配图。

fig1_two_derefs.png：页的 /Resources 里 /Z_Im0 是 21 0 R，对象 21 没有定义。
三条取法落在不同的格上：base 不走 Do，那页没有别的文字，layout 得空串；
head 的 [] 已经经 __getitem__ 的 .get_object() 解出 None，又调一次 .get_object()
抛 AttributeError（整页抛）；删掉两处 .get_object() 后 None 交给
isinstance(..., StreamObject)，落进已有的 reason 分支，layout 回到空串。
图对应正文表格的三行。

依据：E:\\Open-sourse\\pypdf 三棵树（wt/r7-4662-base、wt/r7-4662、去掉
两处 .get_object() 的复制树），见 .yan/多解一次_pypdf/记录.md。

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

LL, LR = 60, 560
VL, VR = 620, 1040
CL, CR = 1060, 1340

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
        d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    # ---- 抬头 ----
    text(60, 44, "同一条悬空的引用：[] 解出 None，再解一次 .get_object() 就崩", 38, INK, bold=True)
    text(60, 106, "DictionaryObject.__getitem__ 已经解过引用；第二次 .get_object() 是白写的，除非第一次给了 None。", 21, MUTED)

    # ---- 左列 ----
    panel(LL, LR, 160, 340, None)
    text(LL + 26, 176, "页的 /Resources", 22, INK, bold=True)
    text(LL + 26, 212, "/XObject << /Z_Im0 21 0 R >>", 24, INK, bold=True, mono=True,
         max_right=LR - 14)
    text(LL + 26, 256, "条目是间接引用，指向对象 21", 19, MUTED, max_right=LR - 14)
    line([(LL + 310, 340), (LL + 310, 372)], head=True)
    text(LL + 326, 344, "间接引用", 17, MUTED)

    tint_panel(LL, LR, 372, 486, TINT, MUTED)
    text(LL + 26, 388, "对象 21 的本体", 22, INK, bold=True)
    text(LL + 26, 424, "没有定义", 26, RED, bold=True)
    text(LL + 160, 430, "reader 打一行 Object 21 0 not defined.", 17, MUTED, max_right=LR - 14)

    panel(LL, LR, 530, 640, INK)
    text(LL + 26, 548, "PdfObject.get_object() 默认 return self", 20, INK, bold=True,
         max_right=LR - 14)
    text(LL + 26, 584, "正常对象上再解一次是空操作", 18, MUTED, max_right=LR - 14)
    text(LL + 26, 612, "只有 IndirectObject 才去 reader 取对象", 18, MUTED, max_right=LR - 14)

    # ---- 右列 ----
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

    row(160, INK, "base · 不走 Do",
        "layout 不解析 form 操作数",
        "那页内容只有 q /Z_Im0 Do Q",
        "''", INK, "空串",
        "''", WHITE, INK, "base 返回空串", "不是这页的答案", WHITE)

    row(340, RED, "head fc672153 · 解了两次",
        r'xobjects[operand].get_object()',
        "[] 已由 __getitem__ 解出 None，再调一次",
        "None", RED, "→ .get_object()",
        "AttributeError", RED_TINT, RED, "'NoneType' object has no", "attribute 'get_object'", WHITE)

    row(520, GREEN, "删掉两处 .get_object()",
        "xobjects[operand]",
        "None 交给 isinstance(..., StreamObject)",
        "False", GREEN, "→ reason",
        "''", GREEN_TINT, GREEN, "the XObject is not a stream", "layout 回到空串", WHITE)

    # ---- 底部判据 ----
    line([(60, 724), (W - 60, 724)], color=LINE, width=2)
    text(60, 744, "两处 .get_object() 各自都会炸：第 92 行（/XObject 自己悬空）与第 98 行（条目悬空）。", 21, MUTED)
    text(60, 776, "删掉之后，isinstance(None, StreamObject) 为 False，落进已有的 reason 分支。", 21, MUTED)

    return im


def main() -> Path:
    im = draw(with_text=True)

    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4 and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_two_derefs.png"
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
