"""重绘《同一台四卡 2080Ti，从稠密 27B 换到 MoE 35B-A3B》一文的配图。

- fig1_memory_ledger.png（Pillow）：两代模型在同一张卡上的显存账——权重多拿一笔、
  KV 少一笔，池子反而大三倍。数字取自启动日志的 KV cache size 与 nvidia-smi 占用。
- fig2_speed_split.png（matplotlib）：单路解码的四档，把 13 倍拆成模型 3.4 倍与
  投机解码 3.8 倍。数字取自 2026-11-19 与 2026-12-14 两批采集。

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

CARD_MIB = 22528          # nvidia-smi 报的单卡上限
LEDGER = {
    "dense": {"weight": 6914, "kv": 10847, "rest": 2712},
    "moe": {"weight": 10820, "kv": 8490, "rest": 860},
}


def make_fig1() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1600, 790
    X0, X1 = 100, 1500
    SCALE = (X1 - X0) / CARD_MIB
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

    def px(mib: float) -> float:
        return X0 + mib * SCALE

    text(100, 48, "每张 2080Ti 的显存账：权重多拿一笔，KV 少一笔", 44, bold=True)
    text(100, 122, "硬件上限 22,528 MiB · 稠密 27B 用 0.92，MoE 35B-A3B 用 0.94", 26, MUTED)

    # 上限虚线
    for y in range(196, 560, 16):
        d.line((X1, y, X1, y + 8), fill=MUTED, width=2)
    text(X1, 168, "22,528 MiB", 22, MUTED, anchor="rt")

    rows = [
        ("dense", "稠密 Qwen3.8-27B-FP8 · 2026-11-19", 236,
         "KV 池 694,181 token · 每卡每 token 16 KiB", BLUE),
        ("moe", "MoE Qwen4-35B-A3B-FP8 · 2026-12-14", 420,
         "KV 池 2,076,763 token · 每卡每 token 约 4.2 KiB", GREEN),
    ]
    seg_style = [("weight", "权重", "#e9eef7", BLUE),
                 ("kv", "KV", "#dcebe4", GREEN),
                 ("rest", "余量", "#efe9e6", MUTED)]

    for key, label, y0, pool, edge in rows:
        text(100, y0 - 44, label, 28, INK, bold=True)
        x = X0
        for sk, sname, fill, sc in seg_style:
            w = LEDGER[key][sk] * SCALE
            d.rectangle((x, y0, x + w, y0 + 84), fill=fill, outline=sc, width=2)
            if w > 130:
                cx = x + w / 2
                text(cx, y0 + 16, sname, 26, INK, bold=True, anchor="mt")
                text(cx, y0 + 52, f"{LEDGER[key][sk]:,} MiB", 22, MUTED, anchor="mt")
            x += w
        # 余量太窄时写到条外
        rest_w = LEDGER[key]["rest"] * SCALE
        if rest_w <= 130:
            text(x + 14, y0 + 30, f"余 {LEDGER[key]['rest']:,}", 22, MUTED)
        text(100, y0 + 100, pool, 24, MUTED)

    text(100, 606, "权重多拿五成多，每 token 的 KV 便宜 3.8 倍——池子从 69.4 万涨到 208 万 token。", 28, INK)
    text(100, 656, "KV 精度 fp16 → fp8 省一半，全注意力层 16 → 10 层再省近四成。", 25, MUTED)
    text(100, 722, "来源：启动日志的 GPU KV cache size 与 nvidia-smi 实测占用 · 2026-11-19 / 2026-12-14", 22, MUTED)

    out = HERE / "fig1_memory_ledger.png"
    im.save(out)
    print(out)
    return out


def make_fig2() -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for p in (FONT, FONT_BOLD):
        font_manager.fontManager.addfont(str(p))
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(FONT)).get_name()

    labels = ["27B\n关掉投机", "27B\n开 MTP3", "35B-A3B\n关掉投机", "35B-A3B\n开投机"]
    values = [23.5, 17.6, 80.0, 306.0]
    colors = [BLUE, MUTED, BLUE, GREEN]

    fig, ax = plt.subplots(figsize=(11.6, 6.0), dpi=150)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_color("#b7c4c7")
    ax.tick_params(colors=MUTED, labelsize=12)
    ax.grid(True, axis="y", color=LINE, linewidth=0.7)

    bars = ax.bar(range(4), values, width=0.56, color=colors)
    for b, v in zip(bars, values):
        ax.annotate(f"{v:g}", (b.get_x() + b.get_width() / 2, v),
                    textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=13, color=INK, fontweight="bold")

    ax.set_yscale("log")
    ax.set_ylim(10, 900)
    ax.set_yticks([10, 30, 100, 300])
    ax.set_yticklabels(["10", "30", "100", "300"])
    ax.set_xticks(range(4))
    ax.set_xticklabels(labels, fontsize=12, color=INK)
    ax.set_xlim(-0.6, 3.6)
    ax.set_ylabel("单路解码 tok/s（对数轴）", fontsize=12, color=MUTED)
    ax.set_title("都关掉投机是 23.5 → 80，再开投机是 80 → 306", fontsize=15, color=INK, pad=16)

    ax.text(1.0, 130, "换模型 ×3.4", fontsize=13, color=BLUE, ha="center", fontweight="bold")
    ax.text(2.5, 430, "开投机 ×3.8", fontsize=13, color=GREEN, ha="center", fontweight="bold")
    ax.text(1.5, 620, "27B 那档试过 MTP3：17.6 tok/s，比关着还慢四分之一",
            fontsize=11, color=MUTED, ha="center")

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
    out = HERE / "fig2_speed_split.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(out)
    return out


if __name__ == "__main__":
    make_fig1()
    make_fig2()