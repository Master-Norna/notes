"""重绘《PowerShell 5.1 读 UTF-8 无 BOM 脚本》一文的配图。

fig1_bytes.png：同一串字节，UTF-8 按 3 字节切、GBK 按 2 字节切，切法错开后
最后一个残字节把后面的字节一起吃掉。两条样本都来自 2026-12-04 本机实测：
`'中'`（吞掉收尾引号 0x27，字符串跨行，解析报错）与 `新建文件夹\\out`
（吞掉反斜杠 0x5C，两段路径并成一段，不报错）。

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
RED = "#ad5144"
BG = "#f6f5f0"
TINT_A, TINT_B = "#eef1f2", "#ffffff"

W, H = 1600, 1080
M = 90


def make() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []

    def text(x, y, value, size=24, color=INK, bold=False, mono=False, anchor="lt"):
        path = MONO if mono else (FONT_BOLD if bold else FONT)
        font = ImageFont.truetype(str(path), size)
        box = d.textbbox((x, y), value, font=font, anchor=anchor)
        assert box[0] >= 0 and box[2] <= W, (value, box)
        assert box[1] >= 0 and box[3] <= H, (value, box)
        for prev, pbox in boxes:
            overlap = (min(box[2], pbox[2]) > max(box[0], pbox[0])
                       and min(box[3], pbox[3]) > max(box[1], pbox[1]))
            assert not overlap, (value, prev)
        boxes.append((value, box))
        d.text((x, y), value, font=font, fill=color, anchor=anchor)
        return box

    def track(y, caption, cells, groups, labels, cw, ch, bad=None):
        """一行字节格：按 groups 分组，组上方写这一组解出来的字符。

        y 是 caption 的顶：caption 占 y..y+28，字标贴 y+72，格子从 y+80 起。
        bad 是被吞掉的那个字节的下标，用红框标出来。
        """
        text(M, y, caption, 22, MUTED)
        cy = y + 80
        for gi, ((start, count), label) in enumerate(zip(groups, labels)):
            x0 = M + start * cw
            x1 = M + (start + count) * cw
            d.rectangle([x0, cy, x1, cy + ch], fill=TINT_A if gi % 2 == 0 else TINT_B,
                        outline=LINE)
            text((x0 + x1) / 2, y + 72, label, 30, INK, anchor="mb")
        for i, h in enumerate(cells):
            x0 = M + i * cw
            text(x0 + cw / 2, cy + ch / 2, h, 22, MUTED, mono=True, anchor="mm")
        if bad is not None:
            x0 = M + bad * cw
            d.rectangle([x0 + 1, cy + 1, x0 + cw - 1, cy + ch - 1], outline=RED, width=3)

    def hexes(bs: bytes) -> list[str]:
        return [f"{b:02X}" for b in bs]

    # ---- 抬头 ----
    text(M, 46, "同一串字节，两种切法", 40, INK, bold=True)
    text(M, 104, "文件本身没变。PowerShell 7 按 UTF-8 读，每 3 个字节一个字；", 24, MUTED)
    text(M, 136, "Windows PowerShell 5.1 按 ANSI 代码页读（简体中文是 GBK），每 2 个字节一个字。", 24, MUTED)

    # ---- 样本一：'中' ----
    text(M, 200, "样本一  '中'（左右引号 + 3 个字节）", 28, INK, bold=True)
    b1 = bytes.fromhex("27E4B8AD27")
    track(244, "UTF-8：3 字节切", hexes(b1), [(0, 1), (1, 3), (4, 1)], ["'", "中", "'"],
          120, 58)
    track(414, "GBK：2 字节切", hexes(b1), [(0, 1), (1, 2), (3, 2)], ["'", "涓", "?"],
          120, 58, bad=4)
    text(M, 580, "残下的 0xAD 找不到合法尾字节，把收尾引号 0x27 一起吞了 —— 字符串没有结束，"
                 "解析器从下一行接着找引号。", 22, RED)

    # ---- 样本二：新建文件夹\out ----
    text(M, 650, "样本二  新建文件夹\\out（15 个汉字字节 + 反斜杠 + out）", 28, INK, bold=True)
    b2 = bytes.fromhex("E696B0E5BBBAE69687E4BBB6E5A4B95C6F7574")
    hx = hexes(b2)
    track(694, "UTF-8：3 字节切", hx,
          [(0, 3), (3, 3), (6, 3), (9, 3), (12, 3), (15, 1), (16, 1), (17, 1), (18, 1)],
          ["新", "建", "文", "件", "夹", "\\", "o", "u", "t"], 76, 54)
    track(860, "GBK：2 字节切", hx,
          [(0, 2), (2, 2), (4, 2), (6, 2), (8, 2), (10, 2), (12, 2), (14, 2),
           (16, 1), (17, 1), (18, 1)],
          ["鏂", "板", "缓", "鏂", "囦", "欢", "澶", "筡", "o", "u", "t"], 76, 54, bad=15)
    text(M, 1022, "0xB9 和反斜杠 0x5C 拼成一个字，反斜杠没了 —— 两段路径并成一段，"
                  "路径照样传下去，不报错。", 22, RED)

    out = HERE / "fig1_bytes.png"
    im.save(out)
    return out


if __name__ == "__main__":
    print(make())
