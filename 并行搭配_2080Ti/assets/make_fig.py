"""重绘《四张 2080Ti 跑 27B》一文的配图。

- fig1_topo.png（Pillow）：讲卡怎么连——两两成组、组内 PHB、跨组 SYS、无 P2P、
  GPU2 只有 x8。数字取自 `nvidia-smi topo -m` 与 `topo -p2p`（2026-11-19）。
- fig2_kv_decode.png（matplotlib）：讲后果——同一模型换 KV 精度，短上下文与 90K
  两处的解码速度。数据取自同一台机器的历史对照表。

在本目录运行：python make_fig.py
设 CJK_FONT / CJK_FONT_BOLD 可覆盖平台字体路径。
"""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE  # 图就存在 assets/
FONT = Path(os.environ.get("CJK_FONT", "C:/Windows/Fonts/msyh.ttc"))
FONT_BOLD = Path(os.environ.get("CJK_FONT_BOLD", str(FONT.with_name("msyhbd.ttc"))))
if not FONT.exists():
    raise SystemExit("Set CJK_FONT to a CJK font (e.g. Noto Sans CJK).")
if not FONT_BOLD.exists():
    FONT_BOLD = FONT

INK, MUTED, LINE = "#202c33", "#59676e", "#d4dbda"
BLUE, GREEN, RED = "#306ca0", "#20725a", "#ad5144"
BG = "#f6f5f0"


def make_fig1() -> Path:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1600, 1020
    M = 100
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

    def connector(p0, p1, color=LINE, width=3):
        d.line((p0[0], p0[1], p1[0], p1[1]), fill=color, width=width)

    text(M, 56, "四张 2080 Ti 是怎么连的", 46, bold=True)
    text(M, 132, "同一块 X99 板 · 两两成组 · 没有 NVLink，也没有 P2P", 27, MUTED)

    # ---- CPU ----
    cpu_top, cpu_bot = 236, 336
    card(180, cpu_top, 760, cpu_bot, "#e9eef7", BLUE)
    card(840, cpu_top, 1420, cpu_bot, "#e9eef7", BLUE)
    text(210, cpu_top + 18, "CPU0 · NUMA node0", 27, INK, bold=True)
    text(210, cpu_top + 58, "E5-2698 v4 · 20 核 40 线程", 23, MUTED)
    text(870, cpu_top + 18, "CPU1 · NUMA node1", 27, INK, bold=True)
    text(870, cpu_top + 58, "E5-2698 v4 · 20 核 40 线程", 23, MUTED)

    # QPI
    connector((760, 286), (840, 286), MUTED, 3)
    text(800, 196, "QPI", 23, MUTED, anchor="mb")
    text(800, 356, "跨 NUMA：访问对方内存", 22, MUTED, anchor="mt")

    # ---- GPU ----
    gy0, gy1 = 500, 664
    gpus = [
        (180, 420, "GPU0", "22 GB · Gen3 x16", INK),
        (500, 740, "GPU1", "22 GB · Gen3 x16", INK),
        (860, 1180, "GPU2", "22 GB · Gen3 x8", RED),
        (1180, 1500, "GPU3", "22 GB · Gen3 x16", INK),
    ]
    for x0, x1, name, spec, color in gpus:
        fill = "#f6e3df" if color is RED else "#dcebe4"
        edge = color if color is RED else GREEN
        card(x0, gy0, x1, gy1, fill, edge)
        text(x0 + 24, gy0 + 22, name, 30, color, bold=True)
        text(x0 + 24, gy0 + 66, spec, 24, color if color is RED else MUTED)

    # CPU → GPU 竖线
    for cx in ((180 + 420) // 2, (500 + 740) // 2, (860 + 1180) // 2, (1180 + 1500) // 2):
        connector((cx, cpu_bot), (cx, gy0), LINE, 3)
    text((180 + 420) // 2 - 8, 422, "PCIe 根桥", 21, MUTED, anchor="rb")

    # 组内 PHB
    connector((420, 582), (500, 582), GREEN, 4)
    connector((1180, 582), (860, 582), GREEN, 4)
    text(286, 690, "组内 PHB：同一个 PCIe 根桥", 23, GREEN)
    text(1010, 690, "组内 PHB：同一个 PCIe 根桥", 23, GREEN)

    # ---- 结论 ----
    text(M, 760, "组内 = PHB（同一根桥）；跨组 = SYS（过 QPI 和对方的内存）", 27, INK)
    text(M, 812, "topo -p2p 全为 CNS：四张卡之间没有一条显存直通路。", 30, RED, bold=True)
    text(M, 866, "TP2 用 GPU0+GPU1，每层 allreduce 走组内；TP4 每层跨一次 QPI。", 26, MUTED)
    text(M, 944, "来源：nvidia-smi topo -m / topo -p2p · 2026-11-19", 22, MUTED)

    out = ASSETS / "fig1_topo.png"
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

    # (短上下文, 90K) —— 同一台机器、同一模型的历史对照
    series = [
        ("TP2 + int8 KV", 34.5, 2.3, RED, "--", "o"),
        ("TP4 + int8 KV", 17.5, 1.0, RED, "-", "s"),
        ("TP4 + fp16 KV · MTP3", 17.6, 17.6, BLUE, "-", "^"),
        ("TP4 + fp16 KV · 关 MTP", 23.5, 23.5, GREEN, "-", "o"),
    ]

    fig, ax = plt.subplots(figsize=(11.6, 6.0), dpi=150)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_color("#b7c4c7")
    ax.tick_params(colors=MUTED, labelsize=11)
    ax.grid(True, axis="y", color=LINE, linewidth=0.7)

    xs = [0, 1]
    for name, short, long_, color, ls, marker in series:
        ax.plot(xs, [short, long_], color=color, linestyle=ls, linewidth=2.2,
                marker=marker, markersize=8)
        if short not in (17.5, 17.6):  # 这两个起点重合，只标一次会在图上打架
            ax.annotate(f"{short:g} tok/s", (0, short), textcoords="offset points",
                        xytext=(-16, 0), ha="right", va="center", fontsize=11, color=color)

    # 右端直接写名字，不用图例：四条线，名字写在落点上更好认
    dy = {"TP2 + int8 KV": 0, "TP4 + int8 KV": 0,
          "TP4 + fp16 KV · MTP3": -9, "TP4 + fp16 KV · 关 MTP": 9}
    for name, short, long_, color, ls, marker in series:
        ax.annotate(f"{name} · {long_:g}", (1, long_), textcoords="offset points",
                    xytext=(16, dy[name]), ha="left", va="center",
                    fontsize=11, color=color)

    ax.set_yscale("log")
    ax.set_ylim(0.75, 60)
    ax.set_yticks([1, 2, 5, 10, 20, 50])
    ax.set_yticklabels(["1", "2", "5", "10", "20", "50"])
    ax.set_xticks(xs)
    ax.set_xticklabels(["短上下文（4K 以内）", "90K 上下文"], fontsize=13, color=INK)
    ax.set_xlim(-0.42, 1.52)
    ax.set_ylabel("解码速度（tok/s，单路）", fontsize=12, color=MUTED)

    ax.set_title("同一个模型，换一种 KV 精度：短上下文差两倍，90K 差二十倍",
                 fontsize=15, color=INK, pad=16)

    ax.text(0.52, 33, "fp16 两条是平的：每 token 43 ms，与上下文长度无关",
            fontsize=11, color=MUTED, ha="center")
    ax.text(0.30, 1.08, "int8 两条都塌", fontsize=11, color=RED, ha="center")

    fig.tight_layout()

    # 自查：所有文字框两两不重叠，也不越出画布
    from matplotlib.text import Text
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = [(t.get_text(), t.get_window_extent(renderer), t)
             for t in fig.findobj(Text) if t.get_text().strip()]
    # 有些 Text（如未启用的 offset 模板）没进布局，包围盒是单位方框，跳过
    boxes = [b for b in boxes if b[1].width > 1 and b[1].height > 1]
    for i, (name_a, box_a, ta) in enumerate(boxes):
        assert box_a.x0 >= 0 and box_a.y0 >= 0, (name_a, box_a)
        assert box_a.x1 <= fig.bbox.x1 and box_a.y1 <= fig.bbox.y1, (name_a, box_a)
        for name_b, box_b, tb in boxes[i + 1:]:
            # 轴标签与它的刻度标签本来就贴着，不算重叠
            if ta.axes is not None and ta is ta.axes.yaxis.label:
                continue
            overlap = (min(box_a.x1, box_b.x1) > max(box_a.x0, box_b.x0)
                       and min(box_a.y1, box_b.y1) > max(box_a.y0, box_b.y0))
            assert not overlap, (name_a, box_a, name_b, box_b)

    fig.tight_layout()
    out = ASSETS / "fig2_kv_decode.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(out)
    return out


if __name__ == "__main__":
    make_fig1()
    make_fig2()
