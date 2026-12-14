"""重绘《在四张 2080Ti 上用 vLLM 跑 Qwen4-35B-A3B》一文的配图。

- fig1_context_speed.png（matplotlib）：预填与解码两条速率随上下文长度怎么走——
  预填几乎持平，解码在 256K 掉下来。数据取自 2026-12-14 的斜率法实测。
- fig2_spec_step.png（Pillow）：投机解码的一步为什么值——同一遍权重读取，
  关掉出 1 个 token，开着平均出 5.3 个。数字取自 SPEC=0 的 A/B 与接受率统计。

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

INK, MUTED, LINE = "#202c33", "#59676e", "#d4dbda"
BLUE, GREEN, RED = "#306ca0", "#20725a", "#ad5144"
BG = "#f6f5f0"

# 2026-12-14 斜率法实测：temperature=0、ignore_eos 定长、两种输出长度求斜率。
CONTEXTS = ["短上下文", "4K", "32K", "128K", "256K"]
PREFILL = [None, 2200, 2830, 2970, 2920]
DECODE = [306, (125, 164), 203, 176, 82]


def make_fig1() -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for p in (FONT, FONT_BOLD):
        font_manager.fontManager.addfont(str(p))
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(FONT)).get_name()

    fig, ax = plt.subplots(figsize=(11.6, 6.0), dpi=150)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_color("#b7c4c7")
    ax.tick_params(colors=MUTED, labelsize=12)
    ax.grid(True, axis="y", color=LINE, linewidth=0.7)

    xs = list(range(len(CONTEXTS)))

    # 预填：一个点一条线，几乎平
    px = [i for i, v in enumerate(PREFILL) if v is not None]
    pv = [PREFILL[i] for i in px]
    ax.plot(px, pv, color=BLUE, linewidth=2.2, marker="o", markersize=8)
    for i, v in zip(px, pv):
        ax.annotate(f"{v}", (i, v), textcoords="offset points", xytext=(0, 12),
                    ha="center", fontsize=11, color=BLUE)

    # 解码：4K 那一档是两次测量的区间，画成竖线段；其余是单点，不连线
    for i, v in enumerate(DECODE):
        if isinstance(v, tuple):
            lo, hi = v
            ax.plot([i, i], [lo, hi], color=RED, linewidth=3.0, solid_capstyle="butt")
            ax.annotate(f"{lo}–{hi}", (i, lo), textcoords="offset points",
                        xytext=(0, -20), ha="center", fontsize=11, color=RED)
        else:
            ax.plot([i], [v], color=RED, linewidth=0, marker="o", markersize=9)
            ax.annotate(f"{v}", (i, v), textcoords="offset points", xytext=(0, 13),
                        ha="center", fontsize=12, color=RED, fontweight="bold")
    ax.plot([], [], color=RED, linewidth=2.4, marker="o", markersize=9, label="单路解码")
    ax.plot([], [], color=BLUE, linewidth=2.2, marker="o", markersize=8, label="预填")

    ax.set_yscale("log")
    ax.set_ylim(50, 6000)
    ax.set_yticks([100, 300, 1000, 3000])
    ax.set_yticklabels(["100", "300", "1000", "3000"])
    ax.set_xticks(xs)
    ax.set_xticklabels(CONTEXTS, fontsize=13, color=INK)
    ax.set_xlim(-0.35, len(CONTEXTS) - 0.65)
    ax.set_ylabel("tok/s（对数轴）", fontsize=12, color=MUTED)
    ax.set_title("预填几乎持平，解码在 256K 掉到 82", fontsize=15, color=INK, pad=16)
    ax.legend(loc="center left", frameon=False, fontsize=12)

    ax.text(2.4, 950, "4K 到 128K 在 125–203 之间起伏\n真正掉下来的是 256K 的 82",
            fontsize=12, color=MUTED, ha="center", va="center")

    fig.tight_layout()

    from matplotlib.text import Text
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = [(t.get_text(), t.get_window_extent(renderer), t)
             for t in fig.findobj(Text) if t.get_text().strip()]
    boxes = [b for b in boxes if b[1].width > 1 and b[1].height > 1]
    for i, (name_a, box_a, ta) in enumerate(boxes):
        assert box_a.x0 >= 0 and box_a.y0 >= 0, (name_a, box_a)
        assert box_a.x1 <= fig.bbox.x1 and box_a.y1 <= fig.bbox.y1, (name_a, box_a)
        for name_b, box_b, tb in boxes[i + 1:]:
            if ta.axes is not None and ta is ta.axes.yaxis.label:
                continue
            overlap = (min(box_a.x1, box_b.x1) > max(box_a.x0, box_b.x0)
                       and min(box_a.y1, box_b.y1) > max(box_a.y0, box_b.y0))
            assert not overlap, (name_a, box_a, name_b, box_b)

    fig.tight_layout()
    out = HERE / "fig1_context_speed.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(out)
    return out


def make_fig2() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1600, 900
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[str, tuple]] = []

    def text(x, y, value, size=28, color=INK, bold=False, anchor="lt"):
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

    def card(x0, y0, x1, y1, fill, outline, width=2):
        d.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=fill,
                            outline=outline, width=width)

    def arrow(x0, y0, x1, y1, color=MUTED, width=4):
        d.line((x0, y0, x1 - 16, y1), fill=color, width=width)
        d.polygon([(x1, y1), (x1 - 18, y1 - 11), (x1 - 18, y1 + 11)], fill=color)

    text(100, 52, "投机解码的一步：同一遍权重读取，出 1 个还是 5.3 个", 46, bold=True)
    text(100, 130, "MoE 解码是访存瓶颈 · 读一遍权重的成本固定，产出几个 token 决定速率", 27, MUTED)

    # ---- 第一行：关掉 ----
    text(100, 216, "关掉投机解码", 30, RED, bold=True)
    card(100, 268, 560, 396, "#f6e3df", RED)
    text(132, 296, "一遍权重读取", 32, INK, bold=True)
    text(132, 344, "每卡 10.57 GiB", 25, MUTED)
    arrow(576, 332, 664, 332)
    card(680, 268, 1000, 396, "#efe9e6", MUTED)
    text(712, 296, "前向一步", 32, INK, bold=True)
    text(712, 344, "只解出 1 个 token", 25, MUTED)
    arrow(1016, 332, 1104, 332)
    text(1130, 288, "79–80 tok/s", 46, RED, bold=True)
    text(1130, 356, "短上下文与 4K 两档", 24, MUTED)

    # ---- 第二行：开着 ----
    text(100, 470, "开着投机解码（dflash2，草稿 7 个）", 30, GREEN, bold=True)
    card(100, 522, 560, 650, "#dcebe4", GREEN)
    text(132, 550, "同一遍权重读取", 32, INK, bold=True)
    text(132, 598, "7 个候选一次批量验证", 25, MUTED)
    arrow(576, 586, 664, 586)
    card(680, 522, 1000, 650, "#dcebe4", GREEN)
    text(712, 550, "平均接受 5.3 个", 32, INK, bold=True)
    text(712, 598, "草案接受率 62%", 25, MUTED)
    arrow(1016, 586, 1104, 586)
    text(1130, 542, "306 tok/s", 46, GREEN, bold=True)
    text(1130, 610, "短上下文，斜率法", 24, MUTED)

    # 两行之间点明：第一格是同一件事
    text(100, 414, "两行的第一格是同一件事：把权重从显存里读一遍", 25, MUTED)

    text(100, 716, "每一步只激活 8 / 256 个专家，算力用不满；权重读一遍的成本却固定。", 28, INK)
    text(100, 764, "草稿模型给 7 个候选，主模型把它们并进同一次前向，读一遍就多出几个 token。", 26, MUTED)
    text(100, 836, "A/B（2026-12-14）：SPEC=0 得 80 / 79 tok/s，恢复后 306 / 125。", 23, MUTED)

    out = HERE / "fig2_spec_step.png"
    im.save(out)
    print(out)
    return out


if __name__ == "__main__":
    make_fig1()
    make_fig2()