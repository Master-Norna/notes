"""重绘《vLLM 的 gpu-memory-utilization 0.92 不是 92%》一文的配图。

一张横向堆叠条：每张 2080Ti 的 22,528 MiB 去了哪。
数字取自 2026-11-19 的采集：权重 29 GB / 4，KV 694,181 token × 16 KiB，
实测占用 20,473 MiB。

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
BLUE, GREEN, RED, GREY = "#306ca0", "#20725a", "#ad5144", "#c9cfcc"
BG = "#f6f5f0"

TOTAL = 22528
WEIGHTS = 6914
KV = 10847
REST = 2712
FREE = TOTAL - WEIGHTS - KV - REST  # 2055

W, H = 1400, 620
X0, X1 = 120, 1280
BAR_Y0, BAR_Y1 = 270, 360


def main() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []
    segs: list[tuple[int, int]] = []

    def text(x, y, value, size=26, color=INK, bold=False, anchor="lt"):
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

    def width(mib: int) -> float:
        return (X1 - X0) * mib / TOTAL

    def seg_x(start_mib: int) -> float:
        return X0 + width(start_mib)

    text(120, 56, "每张 2080 Ti 的 22,528 MiB 去了哪", 44, bold=True)
    text(120, 124, "四卡 TP4 · FP16 KV · 池子 694,181 token · 实测占用 20,473 MiB", 25, MUTED)

    plan = [
        (0, WEIGHTS, BLUE, "权重"),
        (WEIGHTS, KV, GREEN, "KV"),
        (WEIGHTS + KV, REST, RED, "其余"),
        (WEIGHTS + KV + REST, FREE, GREY, "未用"),
    ]
    for start, size, color, name in plan:
        x0, x1 = seg_x(start), seg_x(start + size)
        d.rectangle((x0, BAR_Y0, x1, BAR_Y1), fill=color)
        segs.append((int(x0), int(x1)))

    # 段内只写放得下的两项
    text((segs[0][0] + segs[0][1]) / 2, (BAR_Y0 + BAR_Y1) / 2 - 18, f"{WEIGHTS:,}",
         30, "#ffffff", bold=True, anchor="mt")
    text((segs[0][0] + segs[0][1]) / 2, (BAR_Y0 + BAR_Y1) / 2 + 18, "MiB",
         20, "#ffffff", anchor="mt")
    text((segs[1][0] + segs[1][1]) / 2, (BAR_Y0 + BAR_Y1) / 2 - 18, f"{KV:,}",
         30, "#ffffff", bold=True, anchor="mt")
    text((segs[1][0] + segs[1][1]) / 2, (BAR_Y0 + BAR_Y1) / 2 + 18, "MiB",
         20, "#ffffff", anchor="mt")

    # 其余与未用太窄，引线到上方
    text((segs[2][0] + segs[2][1]) / 2, 188, f"其余 {REST:,}", 24, RED, anchor="ms")
    d.line((segs[2][0] + 10, 216, segs[2][0] + 10, BAR_Y0 - 4), fill=RED, width=3)
    text((segs[3][0] + segs[3][1]) / 2, 158, f"未用 {FREE:,}", 24, MUTED, anchor="ms")
    d.line((segs[3][0] + 10, 186, segs[3][0] + 10, BAR_Y0 - 4), fill=MUTED, width=3)

    # 两端与基线
    text(X0, BAR_Y1 + 18, "0", 22, MUTED)
    text(X1, BAR_Y1 + 18, "22,528 MiB（硬件上限）", 22, MUTED, anchor="rt")
    d.line((X0, BAR_Y0 - 6, X1, BAR_Y0 - 6), fill=INK, width=2)

    # 段名写在条的下方，避免与数字挤在一起
    for (start, size, color, name), (x0, x1) in zip(plan, segs):
        text((x0 + x1) / 2, BAR_Y1 + 52, name, 24, color, bold=True, anchor="mt")

    text(120, 458, "权重 = 29 GB ÷ 4；KV = 694,181 × 16 KiB；其余 = 激活、CUDA Graph、线性注意力状态、通信缓冲。", 23, MUTED)
    text(120, 500, "0.92 的预算是 20,726 MiB，实测比它低 253 MiB。", 23, MUTED)

    # 线段不穿文字框：这里只有两条引线，位置在文字与条之间
    for x in (segs[2][0] + 10, segs[3][0] + 10):
        for _, box in boxes:
            assert not (box[0] <= x <= box[2] and box[1] <= 216 <= box[3]), (x, box)

    out = HERE / "fig1_memory.png"
    im.save(out, optimize=True)
    print(out)
    return out


if __name__ == "__main__":
    main()
