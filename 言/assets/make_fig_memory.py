"""重绘《一份记忆，三个写入者》一文的配图。

时序：两个对话与设置页各自读到 v1，A 先写成 v2；B 带 v1 的凭据写入被拒，
交回 v2 后重写；设置页保存时也撞上冲突，磁盘为正本。

在本目录运行：python make_fig.py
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
BG = "#f6f5f0"

W, H = 1400, 780
LANES = [("对话 A", 210, BLUE), ("对话 B", 540, GREEN), ("设置页", 880, RED), ("磁盘上的记忆", 1190, INK)]


def main() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []
    lines: list[tuple[int, int, int, int]] = []

    def text(x, y, value, size=24, color=INK, bold=False, anchor="lt"):
        font = ImageFont.truetype(str(FONT_BOLD if bold else FONT), size)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, (value, box)
        assert box[1] >= 0 and box[3] <= H, (value, box)
        for prev, pbox in boxes:
            overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                       and min(box[3], pbox[3]) > max(box[1], pbox[1]))
            assert not overlap, (prev, value)
        boxes.append((value, box))
        d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def arrow(x0, y0, x1, y1, color=INK, dashed=False, width=3):
        if dashed:
            # 手绘虚线：按 12 px 一段
            dist = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            steps = int(dist // 12) + 1
            for i in range(0, steps, 2):
                a = i / steps
                b = min(1, (i + 1) / steps)
                d.line((x0 + (x1 - x0) * a, y0 + (y1 - y0) * a,
                        x0 + (x1 - x0) * b, y0 + (y1 - y0) * b), fill=color, width=width)
        else:
            d.line((x0, y0, x1, y1), fill=color, width=width)
        lines.append((x0, y0, x1, y1))
        # 箭头头部
        import math
        ang = math.atan2(y1 - y0, x1 - x0)
        for side in (0.46, -0.46):
            d.line((x1, y1, x1 - 16 * math.cos(ang + side), y1 - 16 * math.sin(ang + side)),
                   fill=color, width=width)

    text(110, 52, "一次写入不是覆盖，是带版本的重试", 42, bold=True)
    text(110, 118, "两个对话与设置页都从 v1 出发；A 先写成 v2，B 与设置页的旧凭据都写不进去。", 24, MUTED)

    # 泳道
    for name, x, color in LANES:
        d.line((x, 192, x, 720), fill=GREY, width=2)
        lines.append((x, 192, x, 720))
        text(x, 172, name, 24, color, bold=True, anchor="ms")

    # 版本节点
    for y, label in [(258, "v1"), (418, "v2"), (548, "v3")]:
        d.ellipse((LANES[3][1] - 13, y - 13, LANES[3][1] + 13, y + 13), fill=BG, outline=INK, width=3)
        text(LANES[3][1] + 24, y - 14, label, 22, INK)

    # 事件：读
    arrow(LANES[0][1], 258, LANES[3][1] - 16, 258, BLUE)
    text(LANES[0][1] + 18, 218, "读，记下 v1 的 stamp", 22, BLUE)
    arrow(LANES[1][1], 258, LANES[3][1] - 16, 258, GREEN)
    text(LANES[1][1] + 18, 278, "读，也记下 v1", 22, GREEN)

    # A 写 v2
    arrow(LANES[0][1], 418, LANES[3][1] - 16, 418, BLUE)
    text(LANES[0][1] + 18, 378, "写 v2（凭据 v1，核对通过）", 22, BLUE)
    text(LANES[3][1] + 24, 438, "落盘 v2", 20, MUTED)

    # B 写，被拒
    arrow(LANES[1][1], 488, LANES[3][1] - 16, 488, GREEN)
    text(LANES[1][1] + 18, 448, "写（凭据 v1）→ 拒", 22, GREEN)
    arrow(LANES[3][1] - 16, 518, LANES[1][1], 518, GREEN, dashed=True)
    text(LANES[1][1] + 18, 528, "交回 v2 正文", 20, MUTED)

    # B 重写 v3
    arrow(LANES[1][1], 588, LANES[3][1] - 16, 588, GREEN)
    text(LANES[1][1] + 18, 598, "重读 v2 后写 v3", 22, GREEN)

    # 设置页保存
    arrow(LANES[2][1], 658, LANES[3][1] - 16, 658, RED)
    text(LANES[2][1] + 18, 618, "保存（base v1）→ 冲突", 22, RED)
    arrow(LANES[3][1] - 16, 688, LANES[2][1], 688, RED, dashed=True)
    text(LANES[2][1] + 18, 698, "磁盘为正本，交回重写", 20, MUTED)

    # 线段不穿文字框
    for x0, y0, x1, y1 in lines:
        for _, box in boxes:
            assert not (box[0] <= x0 <= box[2] and box[1] <= y0 <= box[3]), (x0, y0, box)
            assert not (box[0] <= x1 <= box[2] and box[1] <= y1 <= box[3]), (x1, y1, box)

    out = HERE / "fig1_cas.png"
    im.save(out, optimize=True)
    print(out)
    return out


if __name__ == "__main__":
    main()
