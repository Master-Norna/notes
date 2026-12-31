"""fig1_event_loop_breaks.png: two break points at head 250002e8 when the host
drives tokio's EventLoop itself.

Lane 1 (edge): tick(0) leaves a ready task and sets driver_fresh; the host
calls next_sleep() and gets Some(ZERO), then its zero-timeout poll takes the
reactor's edge (edge-triggered fires once); the next tick sees driver_fresh
and skips the driver, so the ready I/O task has no second edge.

Lane 2 (paused clock): auto-advance only sits on the park timeout path; tick
uses the zero-timeout park_yield and tick(0) does not advance the clock
either, so the next timer never fires under a tick-driven host.

Evidence: D:\\Open-sourse\\tokio\\.yan\\8479-comment.md, .yan/宿主事件循环_tokio/记录.md.
Run: python make_fig.py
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
BG = "#f6f5f0"

W, H = 1560, 1110
boxes: list[tuple[str, tuple]] = []
segs: list[tuple[float, float, float, float]] = []

LEFT_X0, LEFT_X1 = 60, 770
RIGHT_X0, RIGHT_X1 = 830, 1540
BOX_TOP, BOX_STEP, BOX_H = 194, 158, 124

# Lane 1: the edge-triggered host path (5 boxes).
LEFT = [
    ("tick(0)：只轮 driver，不跑任务",
     "driver turn 后留下 ready 任务",
     "→ driver_fresh = true"),
    ("宿主 next_sleep() → Some(ZERO)",
     "只查有没有活，不清 driver_fresh", None),
    ("宿主 poll(timeout = 0)",
     "取走 reactor 的边沿（边沿触发只通知一次）", None),
    ("tick(max_tasks > 0)",
     "poll = max_tasks == 0 || !driver_fresh → false",
     "跳过 driver，只跑任务"),
    ("已就绪的 I/O 任务",
     "没有第二次边沿，停在 Pending", None),
]

# Lane 2: the paused clock path (4 boxes).
RIGHT = [
    ("start_paused(true)",
     "自动推进只在 park 的 timeout 路径", None),
    ("tick 走零超时的 park_yield",
     "tick(0) 也不推进时钟", None),
    ("下一步的计时器",
     "一直没到期", None),
    ("同一份探针换 park 驱动",
     "能完成（probe_e → probe_f）", None),
]


def draw(with_text: bool):
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    def font_for(size, bold, mono):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        return ImageFont.truetype(str(path), size)

    def text(x, y, value, size=24, color=INK, bold=False, mono=False,
             anchor="lt", max_right=None):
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
                d.polygon([(x1, y1), (x1 - 7, y1 - 12), (x1 + 7, y1 - 12)],
                          fill=color)
            elif x1 > x0:
                d.polygon([(x1, y1), (x1 - 12, y1 - 7), (x1 - 12, y1 + 7)],
                          fill=color)

    def box(x0, x1, y0, y1, fill, bar):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=LINE)
        d.rectangle([x0, y0, x0 + 5, y1], fill=bar)

    def lane(rows, x0, x1, fill, bar):
        for i, (t, d1, d2) in enumerate(rows):
            y0 = BOX_TOP + i * BOX_STEP
            box(x0, x1, y0, y0 + BOX_H, fill, bar)
            text(x0 + 24, y0 + 14, t, 20, INK, bold=True, max_right=x1 - 14)
            text(x0 + 24, y0 + 54, d1, 18, INK, max_right=x1 - 14)
            if d2:
                text(x0 + 24, y0 + 82, d2, 18, INK, max_right=x1 - 14)
            if i < len(rows) - 1:
                cx = (x0 + x1) // 2
                y_top = y0 + BOX_H
                y_end = y0 + BOX_STEP - 2
                line([(cx, y_top + 2), (cx, y_end)], color=bar, width=3, head=True)

    text(60, 38, "旧 head 250002e8 上的两条断点：边沿被宿主取走、暂停时钟不推进",
         38, INK, bold=True)
    text(60, 98, "宿主自己驱动 EventLoop：左边靠 driver_fresh 跳过 driver，右边靠零超时的 park_yield 跳过时钟推进。",
         21, MUTED)

    text(60, 150, "① 宿主等待时取走边沿", 22, RED, bold=True)
    text(830, 150, "② 暂停时钟不推进", 22, RED, bold=True)

    lane(LEFT, LEFT_X0, LEFT_X1, RED_TINT, RED)
    lane(RIGHT, RIGHT_X0, RIGHT_X1, RED_TINT, RED)

    line([(60, 984), (1540, 984)], color=LINE, width=2)
    text(60, 1002,
         "合并后（1f8d97c7）：driver_fresh 删掉，tick 每次都转 driver；batch() = driver turn → auto_advance → run_batch。",
         19, MUTED)
    text(60, 1038,
         "想把等待交回 Tokio 时用 park_and_tick()：park 的等待就是 driver turn，之后直接跑任务批次，不再多轮一次 driver。",
         19, MUTED)
    return im


def main() -> Path:
    im = draw(with_text=True)
    for x0, y0, x1, y1 in segs:
        sx0, sx1 = sorted((x0, x1))
        sy0, sy1 = sorted((y0, y1))
        for value, (b0, b1, b2, b3) in boxes:
            hit = (sx1 > b0 - 4 and sx0 < b2 + 4
                   and sy1 > b1 - 4 and sy0 < b3 + 4)
            assert not hit, ("line-crosses-text", value, (x0, y0, x1, y1))
    out = HERE / "fig1_event_loop_breaks.png"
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
