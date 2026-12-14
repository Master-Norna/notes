"""重绘《npm 报「已禁用脚本运行」》一文的配图。

fig1_resolution_gates.png：敲下 npm，PowerShell 先解析到哪个文件，再要过哪
两道关。同一目录里 .ps1 赢过 .cmd（PATHEXT 里没有 .PS1，这不是 PATHEXT 的顺
序）；解析出的 npm.ps1 是脚本，接着要过两道互相独立的关卡——执行策略
Restricted（报 running scripts is disabled / 已禁用脚本运行）与下载标记
MOTW（报 not digitally signed / 未进行数字签名）。npm.cmd 是批处理，两道关
都不过，是一行绕开。

依据：本机 5.1.26100.10248 与 7.6.11 的实测（probe-precedence.ps1 三个 case、
probe-npm.ps1 的 Restricted/RemoteSigned 子进程、probe-motw.ps1 的
Zone.Identifier），见 .yan/脚本禁用_npm/记录.md 与 runs/。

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

W, H = 1400, 1040

# 主流程列与右列
ML, MR = 80, 720            # 主列左右
RL, RR = 790, 1340          # 右列左右
MCX = (ML + MR) // 2        # 主列中线，箭头走这里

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
    text(60, 44, "敲下 npm：会被哪个文件接住，又会被哪道关拦下", 40, INK, bold=True)
    text(60, 106, "PowerShell 把 npm 解析到 npm.ps1——它是脚本，脚本要过执行策略与下载标记两道关。", 22, MUTED)

    # ---- 主流程：输入 → 解析 → 扫描 → 命中 ----
    panel(ML, MR, 168, 244, None)
    text(ML + 26, 184, "npm", 26, INK, bold=True, mono=True)
    text(ML + 26, 218, "你敲下的裸名", 19, MUTED)
    line([(MCX, 244), (MCX, 266)], head=True)

    panel(ML, MR, 266, 350, None)
    text(ML + 26, 284, "Alias → Function → Cmdlet → 外部命令", 22, INK, bold=True, max_right=MR - 14)
    text(ML + 26, 318, "没有同名的别名、函数、cmdlet，落到最后一层", 18, MUTED, max_right=MR - 14)
    line([(MCX, 350), (MCX, 372)], head=True)

    panel(ML, MR, 372, 456, None)
    text(ML + 26, 390, "按目录逐个扫 PATH，同一目录里 .ps1 赢过 .cmd", 22, INK, bold=True, max_right=MR - 14)
    text(ML + 26, 424, "PATHEXT 里没有 .PS1——这不是 PATHEXT 的顺序问题", 18, MUTED, max_right=MR - 14)
    line([(MCX, 456), (MCX, 478)], head=True)

    panel(ML, MR, 478, 562, INK)
    b = text(ML + 26, 496, r"D:\Program Files\npm.ps1", 22, INK, bold=True, mono=True)
    text(b[2] + 14, 498, "（ExternalScript）", 20, MUTED, max_right=MR - 14)
    text(ML + 26, 530, "npm.cmd、npm（bash 脚本）就在旁边，都轮不到", 18, MUTED, max_right=MR - 14)

    # ---- 命中 → 绕开（右列顶）----
    tint_panel(RL, RR, 474, 566, GREEN_TINT, GREEN)
    line([(MR, 520), (RL, 520)], head=True)
    text(742, 490, "绕开", 16, MUTED)
    text(RL + 26, 488, "npm.cmd -v → 10.9.9", 22, GREEN, bold=True, mono=True, max_right=RR - 14)
    text(RL + 26, 522, "显式调用批处理，两道关都不过", 18, MUTED, max_right=RR - 14)
    text(RL + 26, 550, "正文里那条一行解法就是它", 16, MUTED, max_right=RR - 14)

    # ---- 关卡一 ----
    line([(MCX, 562), (MCX, 588)], head=True)
    tint_panel(ML, MR, 588, 672, TINT, MUTED)
    text(ML + 26, 606, "关卡一 · 执行策略是 Restricted 吗？", 22, INK, bold=True, max_right=MR - 14)
    text(ML + 26, 640, "Windows 客户端的默认值；公司 GPO 也能把它关掉", 18, MUTED, max_right=MR - 14)
    line([(MR, 630), (RL, 630)], head=True)
    text(742, 598, "是", 16, MUTED)
    line([(MCX, 672), (MCX, 698)], head=True)
    text(414, 676, "否", 16, MUTED)   # 否放在主列箭头旁

    tint_panel(RL, RR, 578, 682, RED_TINT, RED)
    text(RL + 26, 594, "running scripts is disabled", 22, RED, bold=True, mono=True, max_right=RR - 14)
    text(RL + 26, 626, "已禁用脚本运行", 19, INK, max_right=RR - 14)
    text(RL + 26, 654, "5.1 报英文、7 报中文 · PSSecurityException", 16, MUTED, max_right=RR - 14)

    # ---- 关卡二 ----
    tint_panel(ML, MR, 698, 782, TINT, MUTED)
    text(ML + 26, 716, "关卡二 · 文件带 MOTW 吗？", 22, INK, bold=True, max_right=MR - 14)
    text(ML + 26, 750, "IE/Edge 下载会写 Zone.Identifier（ZoneId=3）", 18, MUTED, max_right=MR - 14)
    line([(MR, 740), (RL, 740)], head=True)
    text(742, 708, "是", 16, MUTED)
    line([(MCX, 782), (MCX, 808)], head=True)
    text(414, 786, "否", 16, MUTED)

    tint_panel(RL, RR, 690, 794, RED_TINT, RED)
    text(RL + 26, 704, "not digitally signed", 22, RED, bold=True, mono=True, max_right=RR - 14)
    text(RL + 26, 736, "未进行数字签名", 19, INK, max_right=RR - 14)
    text(RL + 26, 764, "同一文件 Unblock-File 后恢复运行", 16, MUTED, max_right=RR - 14)

    # ---- 两道关都过 ----
    tint_panel(ML, MR, 808, 892, GREEN_TINT, GREEN)
    text(ML + 26, 826, "两道关都过：npm 运行", 22, GREEN, bold=True, max_right=MR - 14)
    text(ML + 26, 860, "本机 RemoteSigned、npm.ps1 无 MOTW，npm -v exit=0", 18, MUTED, max_right=MR - 14)

    # ---- 底部判据 ----
    line([(60, 936), (W - 60, 936)], color=LINE, width=2)
    text(60, 952, "Get-Command npm 只报最先命中的 npm.ps1；Get-Command npm -All 把三个都列出来：", 21, MUTED)
    text(60, 984, "npm.ps1、npm.cmd、npm（bash 脚本）——关卡只拦得住第一个。", 21, MUTED)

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

    out = HERE / "fig1_resolution_gates.png"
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
