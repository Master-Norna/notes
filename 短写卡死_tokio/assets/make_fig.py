"""fig1_short_write_lanes.png: the same short-write check in poll_write meets
two different short writes. Green lane: the send buffer really is full, so
the kernel armed SOCK_NOSPACE and will emit EPOLLOUT after the peer drains.
Red lane: MAX_RW_COUNT truncated the sendto before the buffer filled, so
SOCK_NOSPACE was never armed and no EPOLLOUT edge can arrive.

Evidence: E:\\Open-sourse\\tokio\\.yan\\evidence-8923.md (WSL2, Linux 6.18.33,
x86_64, 4 KiB pages). Run: python make_fig.py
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

# (x0, x1, y0, y1) of every lane box, then the text rows inside each box.
LEFT_X0, LEFT_X1 = 60, 770
RIGHT_X0, RIGHT_X1 = 830, 1540
BOX_TOP, BOX_STEP, BOX_H = 194, 158, 124
ROWS = 5

LEFT = [
    ("sendto 请求 64 KiB：发送缓冲装不下",
     "内核只拷进一部分，返回短写", None),
    ("新 skb 前查 sk_stream_memory_free()",
     "= false → wait_for_space 里 set_bit(SOCK_NOSPACE)", None),
    ("tokio：短写 0 < n < buf.len()",
     "clear_readiness(evt)（#4970 的优化）", None),
    ("对端读走 → ACK → tcp_check_space",
     "SOCK_NOSPACE 为真 → tcp_new_space",
     "→ sk_stream_write_space → EPOLLOUT 边沿"),
    ("EPOLLOUT 边沿到了",
     "poll_write 继续写，把剩下的写完", None),
]
RIGHT = [
    ("sendto 请求 2 GiB：内核先钳长度",
     "import_ubuf 改成 2147479552，少 4,096", None),
    ("缓冲一直没满：sk_stream_memory_free() = true",
     "wait_for_space 不执行 → 没置 SOCK_NOSPACE", None),
    ("tokio：短写 0 < n < buf.len()",
     "clear_readiness(evt)（同一段判断）", None),
    ("对端读走 → ACK → tcp_check_space",
     "SOCK_NOSPACE 为假 → 直接返回",
     "tcp_new_space / sk_stream_write_space 都没调"),
    ("没有新的 EPOLLOUT 边沿",
     "EPOLLET 下 poll_write 永挂，剩 4,096 字节", None),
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

    text(60, 38, "短写的两种来路：一条有 SOCK_NOSPACE，一条没有", 38, INK, bold=True)
    text(60, 98, "tokio 的 poll_write 在两种短写下都清掉写就绪；差别在内核有没有先置过 SOCK_NOSPACE。",
         21, MUTED)

    text(60, 150, "① 缓冲真的满了", 22, GREEN, bold=True)
    text(830, 150, "② 被 MAX_RW_COUNT 截断", 22, RED, bold=True)

    lane(LEFT, LEFT_X0, LEFT_X1, GREEN_TINT, GREEN)
    lane(RIGHT, RIGHT_X0, RIGHT_X1, RED_TINT, RED)

    line([(60, 984), (1540, 984)], color=LINE, width=2)
    text(60, 1002, "mio 的 epoll 注册带 EPOLLET：边沿触发只认新的可写事件。", 19, MUTED)
    text(60, 1038, "同一个 0 < n && n < buf.len() 判断，把两种短写放进同一条路；只有缓冲满的那一条，内核答应过会再叫醒。",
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
    out = HERE / "fig1_short_write_lanes.png"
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
