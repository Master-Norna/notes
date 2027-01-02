"""Draw the shared-/Resources diagram for the pypdf #4763 note.

Top: the page resource dictionary with 200 Form XObjects that all point back
to the same /Resources object. Bottom left/right: what base and head return
for the same synthetic page and for a 1,200-deep chain.
Run from this directory with: python make_fig.py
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
GREY_FILL = "#eceeea"
BG, WHITE = "#f6f5f0", "#ffffff"
W, H = 1400, 960


def draw(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []
    segs: list[tuple[float, float, float, float]] = []

    def font_for(size, bold=False, mono=False):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        return ImageFont.truetype(str(path), size)

    def text(x, y, value, size=22, color=INK, bold=False, mono=False,
             anchor="lt", max_right=None):
        font = font_for(size, bold, mono)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, ("canvas-x", value, box)
        assert box[1] >= 0 and box[3] <= H, ("canvas-y", value, box)
        if max_right is not None:
            assert box[2] <= max_right, ("cell-overflow", value, box, max_right)
        if with_text:
            for previous, previous_box in boxes:
                overlap = (min(box[2], previous_box[2]) > max(box[0], previous_box[0])
                           and min(box[3], previous_box[3]) > max(box[1], previous_box[1]))
                assert not overlap, ("text-overlap", value, previous)
            boxes.append((value, box))
            d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def panel(x0, y0, x1, y1, fill=WHITE, bar=None):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        if bar:
            d.rectangle([x0, y0, x0 + 5, y1], fill=bar)
        segs.extend([(x0, y0, x1, y0), (x1, y0, x1, y1),
                     (x1, y1, x0, y1), (x0, y1, x0, y0)])

    text(60, 32, "一份 /Resources 被 200 个 Form 共用", 36, INK, bold=True)
    text(60, 86, "共享资源不是树：base 把每个前缀都记成一条路径，深链还会把递归撞破。", 20, MUTED)
    text(1120, 40, "pypdf #4763 · head bf1b677c", 16, MUTED, mono=True)

    # Top: the sharing picture.
    panel(60, 150, 1340, 420, WHITE)
    text(88, 170, "页面资源里的 200 个 Form 共用同一份 /Resources", 22, INK, bold=True, max_right=1310)
    panel(88, 218, 500, 345, GREY_FILL)
    text(108, 230, "页面 /Resources → /XObject", 19, INK, bold=True, max_right=480)
    text(108, 264, "/Im0          1×1 灰度图", 17, INK, mono=True, max_right=480)
    text(108, 292, "/Fm0 … /Fm199  Form XObject", 17, INK, mono=True, max_right=480)
    text(108, 320, "200 个表单各自的 /Resources", 16, MUTED, max_right=480)
    d.line([(502, 282), (556, 282)], fill=MUTED, width=3)
    segs.append((502, 282, 556, 282))
    panel(560, 218, 880, 345, GREY_FILL)
    text(580, 230, "同一份 /Resources 对象", 19, INK, bold=True, max_right=860)
    text(580, 264, "/XObject: /Im0 + /Fm0 …", 17, INK, mono=True, max_right=860)
    text(580, 292, "每个 Form 都指回这里", 17, RED, max_right=860)
    text(580, 320, "（表单的 /Resources = 这份引用）", 16, MUTED, max_right=860)
    d.line([(882, 282), (950, 282)], fill=MUTED, width=3)
    segs.append((882, 282, 950, 282))
    text(970, 232, "n=200 时 base 的 keys()", 18, INK, bold=True, max_right=1310)
    text(970, 266, "201 条，0.47 秒", 19, RED, bold=True, max_right=1310)
    text(970, 300, "head：['/Im0']，0.00 秒", 19, GREEN, bold=True, max_right=1310)
    text(88, 372, "base 的前 3 条： /Im0 、 ['/Fm0', '/Im0'] 、 ['/Fm0', '/Fm1', '/Im0'] … 一路到 200 层", 18, MUTED, max_right=1310)
    text(88, 398, "同一张图在 base 的列表里出现 201 次；唯一图像对象只有 1 个。", 18, MUTED, max_right=1310)

    # Bottom left: base.
    panel(60, 440, 690, 840, RED_TINT, RED)
    text(88, 460, "base 16acf041", 22, RED, bold=True, max_right=660)
    text(88, 502, "keys() = 201 条前缀路径", 19, INK, bold=True, max_right=660)
    text(88, 536, "/Im0", 17, INK, mono=True, max_right=660)
    text(88, 562, "['/Fm0', '/Im0']", 17, INK, mono=True, max_right=660)
    text(88, 588, "['/Fm0', '/Fm1', '/Im0']", 17, INK, mono=True, max_right=660)
    text(88, 614, "… （共 201 条）", 17, MUTED, max_right=660)
    text(88, 662, "n=50 / 100 / 200 → 0.01 / 0.06 / 0.47 秒", 17, INK, mono=True, max_right=660)
    text(88, 700, "1,200 层深链", 19, INK, bold=True, max_right=660)
    text(88, 732, "PdfReadError（里层 RecursionError）", 17, RED, bold=True, max_right=660)
    text(88, 766, "直接 Form XObject → []（None 撞 None）", 17, MUTED, max_right=660)
    text(88, 800, "递归：每嵌套一层，调用一次自己", 17, MUTED, max_right=660)

    # Bottom right: head.
    panel(730, 440, 1340, 840, GREEN_TINT, GREEN)
    text(758, 460, "head bf1b677c", 22, GREEN, bold=True, max_right=1310)
    text(758, 502, "keys() = ['/Im0']", 19, INK, bold=True, max_right=1310)
    text(758, 536, "200 个共享 /Resources 的 Form：0.00 秒", 17, INK, max_right=1310)
    text(758, 574, "1,200 层深链 → 1 个键，0.04 秒", 17, INK, max_right=1310)
    text(758, 612, "seen_objects：indirect_reference，没有则 id()", 17, INK, mono=True, max_right=1310)
    text(758, 644, "seen_xobjects：按 /XObject 字典的身份去重", 17, INK, mono=True, max_right=1310)
    text(758, 682, "迭代 DFS 前序；子节点反序入栈，保持字典顺序", 17, MUTED, max_right=1310)
    text(758, 718, "直接 Form、坏 /XObject 的兄弟图、循环 Form 都有测试", 17, MUTED, max_right=1310)
    text(758, 756, "语料 3,703 份：7 份真实差异，全是前缀路径被收敛", 17, MUTED, max_right=1310)
    text(758, 792, "按对象号算的唯一图像集合不变", 17, MUTED, max_right=1310)

    d.line([(60, 866), (1340, 866)], fill=LINE, width=2)
    segs.append((60, 866, 1340, 866))
    text(60, 886, "实测数字来自 probe_4763_shared.py；语料对照见正文「语料与测试」一节。", 20, INK, max_right=1340)
    text(60, 922, "探针：共享XObject_pypdf/probe_4763_shared.py", 18, MUTED, max_right=1340)
    return im, boxes, segs


def main() -> Path:
    im, boxes, segs = draw(with_text=True)
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4
                   and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))

    out = HERE / "fig1_shared_resources.png"
    im.save(out)

    plain, _, _ = draw(with_text=False)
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
