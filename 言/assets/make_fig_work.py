"""《一张图管一件长活》的配图：一项的凭据变了，往上传播。

两格是同一张图的两个时刻：左格三项都标了成立（seal 记下指纹与前提版本）；
右格平台把文章改了一行，`cmd:` 的指纹对不上，「平台发布」转待复核，
它上面的根跟着不算立住；文件那项没动，也没用。

在本目录运行：python make_fig_work.py
设 CJK_FONT / CJK_FONT_BOLD 可覆盖平台字体路径。
"""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = Path(os.environ.get("CJK_FONT", "C:/Windows/Fonts/msyh.ttc"))
FONT_BOLD = Path(os.environ.get("CJK_FONT_BOLD", str(FONT.with_name("msyhbd.ttc"))))
if not FONT.exists():
    raise SystemExit("Set CJK_FONT to a CJK font (e.g. Noto Sans CJK).")
if not FONT_BOLD.exists():
    FONT_BOLD = FONT

INK, MUTED = "#202c33", "#59676e"
BLUE, GREEN, RED, GREY = "#306ca0", "#20725a", "#ad5144", "#9aa6a2"
BG, FILL = "#f6f5f0", "#fdfcf8"

W, H = 1400, 780
NW, NH = 420, 92           # 节点框
ROOT_Y, PUB_Y, DRAFT_Y = 178, 352, 526

PANELS = [
    (340, "① 刚标完成立"),
    (1060, "② 文章被平台改了一行"),
]
NODES = [
    ("这篇稿子发出去并核验", "test: python check_online.py", ROOT_Y, "根"),
    ("平台发布", "cmd: 文章页", PUB_Y, None),
    ("中文稿定稿", "file: 中文稿.md", DRAFT_Y, None),
]


def main() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    texts: list[tuple[str, tuple]] = []
    segments: list[tuple[tuple, tuple]] = []

    def font(size, bold=False):
        return ImageFont.truetype(str(FONT_BOLD if bold else FONT), size)

    def text(x, y, value, size=22, color=INK, bold=False, anchor="lt"):
        f = font(size, bold)
        box = d.textbbox((x, y), value, font=f, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, (value, box)
        assert box[1] >= 0 and box[3] <= H, (value, box)
        for prev, pbox in texts:
            overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                       and min(box[3], pbox[3]) > max(box[1], pbox[1]))
            assert not overlap, (prev, value)
        texts.append((value, box))
        d.text((x, y), value, font=f, fill=color, anchor=anchor)
        return box

    def arrow(x0, y0, x1, y1, color=INK, dashed=False, width=3):
        d_ = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        steps = max(1, int(d_ // 11))
        for i in range(0 if dashed else 0, steps, 2 if dashed else 1):
            a, b = i / steps, min(1.0, (i + (1 if dashed else 1)) / steps)
            seg = ((x0 + (x1 - x0) * a, y0 + (y1 - y0) * a),
                   (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b))
            segments.append(seg)
            d.line(seg[0] + seg[1], fill=color, width=width)
        # 箭头：朝上
        segments.append(((x1 - 9, y1 + 14), (x1, y1)))
        segments.append(((x1 + 9, y1 + 14), (x1, y1)))
        d.polygon([(x1, y1), (x1 - 9, y1 + 14), (x1 + 9, y1 + 14)], fill=color)

    def node(cx, top, title, anchor, state, color, note=None):
        x0, y0, x1, y1 = cx - NW // 2, top, cx + NW // 2, top + NH
        d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=FILL, outline=color, width=3)
        tbox = text(x0 + 24, y0 + 16, title, 27, INK, bold=True)
        abox = text(x0 + 24, y0 + 56, anchor, 19, MUTED)
        assert abox[2] <= x1 - 20, ("anchor 超框", anchor, abox[2])
        sbox = text(x1 - 20, y0 + 18, state, 21, color, bold=True, anchor="rt")
        assert tbox[2] <= sbox[0] - 16, ("标题撞状态", title)
        if note:
            text(x1 - 20, y0 + 58, note, 19, color, anchor="rt")

    # 两格的标题
    for cx, title in PANELS:
        text(cx, 96, title, 25, INK, bold=True, anchor="mt")
        d.line((cx - NW // 2, 132, cx + NW // 2, 132), fill=GREY, width=2)

    for i, (cx, _) in enumerate(PANELS):
        after = i == 1
        for title, anchor, top, tag in NODES:
            if title.startswith("这篇"):
                state, color = ("待复核", RED) if after else ("成立", GREEN)
            elif title == "平台发布":
                state, color = ("待复核", RED) if after else ("成立", GREEN)
                note = "指纹变了" if after else None
                node(cx, top, title, anchor, state, color, note)
                continue
            else:
                state, color = "成立", GREEN
            node(cx, top, title, anchor, state, color)

        # 前提 → 结论，朝上的箭头
        arrow(cx, DRAFT_Y, cx, PUB_Y + NH)
        arrow(cx, PUB_Y, cx, ROOT_Y + NH,
              color=RED if after else INK, dashed=after)
        text(cx + 16, DRAFT_Y - 48, "needs", 18, MUTED)
        text(cx + 16, PUB_Y - 48, "needs", 18, GREY if not after else RED)

    # 两格的说明
    text(340, 668, "标成立时，seal 记下各凭据的指纹与各前提的说法版本", 21, MUTED, anchor="mt")
    text(1060, 668, "只有一项的凭据变了，它和上面的根一起退回待复核", 21, RED, anchor="mt")
    text(340, 712, "图外：守不挂前提，也没有进度", 20, GREY, anchor="mt")

    # 线不能压在字上
    pad = 4
    for (ax, ay), (bx, by) in segments:
        sx0, sx1 = sorted((ax, bx))
        sy0, sy1 = sorted((ay, by))
        for prev, box in texts:
            hit = (min(sx1 + pad, box[2]) > max(sx0 - pad, box[0])
                   and min(sy1 + pad, box[3]) > max(sy0 - pad, box[1]))
            assert not hit, ("line over text", prev)

    out = HERE / "fig1-propagation.png"
    im.save(out)
    print(out)
    return out


if __name__ == "__main__":
    main()
