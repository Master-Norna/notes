# 8 个专栏的类目图标：灰色画类目本身的形状，朱色点在类目最要紧的那一处
# 与 make_icons.py 同一套笔法（96 网格、灰 #8c959f、朱 #d1603d、圆头线），但一枚对一类，不再按篇生成
# 用法：python assets/make_collections.py；写进 assets/collections/*.svg
import pathlib

GRAY, INK = "#8c959f", "#d1603d"
OUT = pathlib.Path(__file__).resolve().parent / "collections"


def line(x1, y1, x2, y2, c, w):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>'


def rect(x, y, w, h, rx, c, sw, fill="none"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{c}" stroke-width="{sw}"/>'


def path(d, c, w):
    return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def dot(cx, cy, r, c):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>'


def ring(cx, cy, r, c, w):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{c}" stroke-width="{w}"/>'


def wrap(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96">\n'
            + "\n".join(body) + "\n</svg>\n")


ICONS = {}

# PDF 与文档：两页纸错开，前面那页写着字
ICONS["docs"] = [
    path("M64 14 H20 V74", GRAY, 5),
    rect(26, 20, 44, 62, 3, GRAY, 5),
    line(36, 38, 60, 38, INK, 5),
    line(36, 50, 52, 50, INK, 5),
    line(36, 62, 44, 62, GRAY, 5),
]

# Python 工程工具：一只打包箱，中间一道朱色封箱带
ICONS["package"] = [
    path("M20 34 L34 20 H62 L76 34", GRAY, 5),
    rect(20, 34, 56, 44, 3, GRAY, 5),
    line(48, 20, 48, 34, GRAY, 5),
    line(20, 54, 76, 54, INK, 6),
]

# 配置与格式：外层套内层，最里面那一格是朱的
ICONS["config"] = [
    rect(18, 18, 60, 60, 6, GRAY, 5),
    rect(33, 33, 30, 30, 3, GRAY, 5),
    dot(48, 48, 6, INK),
]

# 代码扫描：几行代码，放大镜圈住其中一段
ICONS["scan"] = [
    line(16, 22, 70, 22, GRAY, 5),
    line(16, 38, 58, 38, GRAY, 5),
    line(16, 54, 66, 54, GRAY, 5),
    line(16, 70, 50, 70, GRAY, 5),
    ring(62, 56, 17, INK, 6),
    line(74, 68, 84, 78, INK, 7),
]

# Agent 与任务执行：三步串起来，走到末一步
ICONS["agent"] = [
    rect(10, 39, 18, 18, 4, GRAY, 5),
    line(28, 48, 39, 48, GRAY, 5),
    rect(39, 39, 18, 18, 4, GRAY, 5),
    line(57, 48, 68, 48, GRAY, 5),
    rect(68, 39, 18, 18, 4, INK, 5),
]

# Shell 与命令行：一个终端窗，提示符与光标
ICONS["shell"] = [
    rect(12, 20, 72, 56, 8, GRAY, 5),
    path("M26 42 L38 54 L26 66", INK, 6),
    line(46, 66, 58, 66, GRAY, 5),
]

# 网络、并发与时间：一只钟，指针走到朱色那一格
ICONS["time"] = [
    ring(48, 48, 30, GRAY, 6),
    line(48, 48, 48, 28, GRAY, 5),
    line(48, 48, 62, 58, INK, 5),
    dot(48, 48, 4, GRAY),
]

# 数据与解析：一张小表，其中一格是朱的
ICONS["table"] = [
    rect(16, 22, 64, 52, 3, GRAY, 5),
    line(37, 22, 37, 74, GRAY, 4),
    line(59, 22, 59, 74, GRAY, 4),
    line(16, 39, 80, 39, GRAY, 4),
    line(16, 57, 80, 57, GRAY, 4),
    rect(37, 39, 22, 18, 0, INK, 0, INK),
]


# 人工智能学习笔记：三层网络，最后一层落到朱色那一个
ICONS["ai"] = [
    line(26, 26, 44, 36, GRAY, 3), line(26, 26, 44, 60, GRAY, 3),
    line(26, 48, 44, 36, GRAY, 3), line(26, 48, 44, 60, GRAY, 3),
    line(26, 70, 44, 36, GRAY, 3), line(26, 70, 44, 60, GRAY, 3),
    line(56, 36, 71, 48, GRAY, 3), line(56, 60, 71, 48, GRAY, 3),
    ring(20, 26, 6, GRAY, 4), ring(20, 48, 6, GRAY, 4), ring(20, 70, 6, GRAY, 4),
    ring(50, 36, 6, GRAY, 4), ring(50, 60, 6, GRAY, 4),
    dot(78, 48, 7, INK),
]

# 言：一只对话气泡，最后一句是朱的
ICONS["yan"] = [
    rect(14, 16, 68, 48, 10, GRAY, 5),
    line(28, 32, 68, 32, GRAY, 5),
    line(28, 48, 50, 48, INK, 5),
    path("M32 64 L32 80 L50 64", GRAY, 5),
]


# ---- 2026-12-05 扩：本机环境大类一枚，三篇 Windows 篇目，言类并行篇 ----

# 本机环境：一台机器，三条出口，其中一条在中途断掉
ICONS["env"] = [
    rect(10, 30, 24, 36, 4, GRAY, 5),
    line(34, 36, 82, 36, GRAY, 5),
    line(34, 48, 82, 48, GRAY, 5),
    line(34, 60, 60, 60, INK, 5),
    line(70, 60, 82, 60, INK, 5),
]
# 编码：上行三个字节一格、下行两个字节一格，上行的分界落在下行的格子中间
ICONS["win-enc"] = [
    rect(12, 22, 72, 18, 2, GRAY, 4),
    line(36, 22, 36, 40, GRAY, 4),
    line(60, 22, 60, 40, GRAY, 4),
    rect(12, 58, 72, 18, 2, GRAY, 4),
    line(48, 58, 48, 76, GRAY, 4),
    dot(60, 67, 4.5, INK),
]
# Python 四个入口：三条汇向解释器，第四条停在半路
ICONS["win-py"] = [
    rect(36, 34, 26, 28, 3, GRAY, 5),
    line(10, 14, 34, 32, GRAY, 4),
    line(86, 14, 62, 32, GRAY, 4),
    line(10, 82, 34, 64, GRAY, 4),
    line(86, 82, 72, 71, INK, 4),
    dot(67, 67, 4.5, INK),
]
# 默认终端：两级窗口并排，中间的交接断开
ICONS["win-term"] = [
    rect(8, 26, 32, 44, 4, GRAY, 5),
    line(14, 38, 34, 38, GRAY, 4),
    line(14, 48, 28, 48, GRAY, 4),
    rect(56, 26, 32, 44, 4, GRAY, 5),
    line(62, 38, 82, 38, GRAY, 4),
    line(43, 48, 47, 48, INK, 5),
    line(51, 48, 55, 48, INK, 5),
]
# 并行搭配：四张卡两两成组，组内连着，跨组断开
ICONS["yan-parallel"] = [
    rect(14, 14, 26, 22, 3, GRAY, 5),
    rect(14, 60, 26, 22, 3, GRAY, 5),
    rect(56, 14, 26, 22, 3, GRAY, 5),
    rect(56, 60, 26, 22, 3, GRAY, 5),
    line(27, 36, 27, 60, GRAY, 5),
    line(69, 36, 69, 60, GRAY, 5),
    line(40, 25, 45, 25, INK, 5),
    line(51, 25, 56, 25, INK, 5),
]


# ---- 2026-12-07 扩：行尾一篇、言两篇（记忆写入、显存账） ----

# 行尾：同一串字节两行并排，下行多出一格（CR），分界因此错开
ICONS["win-crlf"] = [
    rect(10, 26, 76, 16, 2, GRAY, 4),
    line(35.3, 26, 35.3, 42, GRAY, 4),
    line(60.7, 26, 60.7, 42, GRAY, 4),
    rect(10, 54, 76, 16, 2, GRAY, 4),
    line(29, 54, 29, 70, GRAY, 4),
    line(48, 54, 48, 70, GRAY, 4),
    line(67, 54, 67, 70, GRAY, 4),
    dot(38.5, 62, 4.5, INK),
]
# 记忆写入：一张记忆卡，两条路进得去，朱色那条在卡口停住
ICONS["yan-mem"] = [
    rect(34, 36, 34, 30, 3, GRAY, 5),
    line(41, 47, 61, 47, GRAY, 4),
    line(41, 55, 55, 55, GRAY, 4),
    line(8, 18, 32, 40, GRAY, 4),
    line(48, 86, 48, 68, GRAY, 4),
    line(88, 18, 76, 30, GRAY, 4),
    line(70, 36, 62, 44, INK, 5),
]
# 显存账：一条 22 GB 的容量条分三段，朱色标出 KV 那一段
ICONS["yan-vram"] = [
    rect(10, 40, 76, 16, 3, GRAY, 5),
    line(34, 40, 34, 56, GRAY, 4),
    line(69, 40, 69, 56, GRAY, 4),
    line(35, 48, 68, 48, INK, 6),
    line(10, 32, 10, 40, GRAY, 4),
    line(86, 32, 86, 40, GRAY, 4),
]

# ---- 2026-12-09 扩：别名一篇 ----
# 别名遮蔽：名字先被上一层壳截住，后面那个程序轮不到
ICONS["win-alias"] = [
    rect(12, 34, 28, 28, 4, GRAY, 4),
    line(18, 44, 34, 44, GRAY, 4),
    line(18, 52, 28, 52, GRAY, 4),
    line(42, 48, 46, 48, INK, 5),
    line(52, 48, 56, 48, INK, 5),
    rect(64, 34, 22, 28, 3, GRAY, 5),
    line(70, 44, 80, 44, GRAY, 4),
    line(70, 52, 76, 52, GRAY, 4),
]

# ---- 2026-12-10 扩：写出编码、KV 量化、一张图三篇 ----
# 写出编码：一张纸写好三行，末一行朱色，笔还搭在纸边
ICONS["win-write"] = [
    rect(12, 16, 52, 64, 4, GRAY, 5),
    line(22, 32, 54, 32, GRAY, 4),
    line(22, 44, 46, 44, GRAY, 4),
    line(22, 56, 38, 56, GRAY, 4),
    line(22, 68, 34, 68, INK, 6),
    line(68, 84, 86, 30, GRAY, 5),
    line(68, 84, 62, 74, GRAY, 4),
]
# KV 量化：两块同一份缓存，一块厚、一块压扁，朱色落在扁的那块里
ICONS["yan-kv"] = [
    rect(12, 20, 32, 56, 4, GRAY, 5),
    line(20, 34, 36, 34, GRAY, 4),
    line(20, 46, 36, 46, GRAY, 4),
    line(20, 58, 30, 58, GRAY, 4),
    rect(54, 48, 30, 28, 4, GRAY, 5),
    line(61, 58, 77, 58, GRAY, 4),
    line(61, 67, 71, 67, INK, 5),
]
# 一张图：根在上、两个前提在下，连线朝上收，根是朱的
ICONS["yan-graph"] = [
    ring(48, 22, 9, INK, 6),
    ring(24, 64, 9, GRAY, 5),
    ring(72, 64, 9, GRAY, 5),
    line(31.2, 51.4, 40.6, 35.0, GRAY, 4),
    line(64.8, 51.4, 55.4, 35.0, GRAY, 4),
]


# ---- 2026-12-14 扩：Windows 四篇（npm 脚本禁用、IWR 进度条、setx 环境变量、码页乱码） ----

# 脚本禁用：名字落在前面的 .ps1 上，中间那道策略关卡不开，后面的 .cmd 轮不到
ICONS["win-npm"] = [
    rect(8, 36, 24, 24, 3, GRAY, 4),
    line(14, 44, 26, 44, GRAY, 3),
    line(14, 52, 22, 52, GRAY, 3),
    line(40, 48, 52, 48, GRAY, 4),
    line(62, 26, 62, 70, INK, 5),
    rect(72, 36, 16, 24, 3, GRAY, 4),
    line(77, 44, 83, 44, GRAY, 3),
    line(77, 52, 81, 52, GRAY, 3),
]
# 进度条：同一份下载两条栏，朱色那条拖得老长，灰色那条一截就完
ICONS["win-iwr"] = [
    rect(10, 24, 76, 18, 2, GRAY, 4),
    line(20, 33, 54, 33, INK, 6),
    rect(10, 54, 76, 18, 2, GRAY, 4),
    line(20, 63, 30, 63, GRAY, 6),
]
# 环境变量三本账：注册表那格写着新条目（朱色），当前进程与子进程两格都没有
ICONS["win-setx"] = [
    rect(14, 12, 68, 18, 2, GRAY, 4),
    line(24, 21, 46, 21, INK, 4),
    rect(14, 39, 68, 18, 2, GRAY, 4),
    line(24, 48, 56, 48, GRAY, 4),
    rect(14, 66, 68, 18, 2, GRAY, 4),
    line(24, 75, 56, 75, GRAY, 4),
]
# 码页：同一股字节进解码器，出来两条，朱色那条是解错的
ICONS["win-cp"] = [
    line(6, 48, 24, 48, GRAY, 5),
    rect(34, 32, 22, 32, 3, GRAY, 4),
    line(66, 40, 88, 40, GRAY, 4),
    line(66, 56, 88, 56, INK, 5),
]


# ---- 2026-12-17 扩：robocopy 退出码一篇 ----

# 退出码轴：刻度 0、8、16，朱线竖在 8 上是真界线；朱点停在 1——第一次成功复制恰好是 1，-ne 0 从那儿误判
ICONS["win-exit"] = [
    line(12, 56, 84, 56, GRAY, 5),
    line(12, 56, 12, 66, GRAY, 4),
    line(84, 56, 84, 66, GRAY, 4),
    line(48, 40, 48, 66, INK, 5),
    dot(16.5, 44, 4.5, INK),
]


# ---- 2026-12-17 扩二：zip 文件名乱码、路径 260 上限两篇 ----

# zip 文件名的分水岭：条目头盒在上，杆下来到朱色分叉点（bit 11）——置位全行业认，
# 未置位两条路各按各的表解，乱码从这里分家
ICONS["win-zip"] = [
    rect(34, 12, 28, 16, 2, GRAY, 4),
    line(48, 28, 48, 41, GRAY, 5),
    dot(48, 48, 5, INK),
    line(44, 54, 24, 74, GRAY, 4),
    line(52, 54, 72, 74, GRAY, 4),
]

# 260 的一道坎：普通路径从左走到朱色墙前停下，文件（灰点）就在墙另一侧——
# 报「找不到」而不是「太长」，墙后约 32767 字符的两条出路图里放不下
ICONS["win-maxpath"] = [
    line(12, 56, 58, 56, GRAY, 5),
    line(66, 36, 66, 76, INK, 6),
    dot(78, 56, 4.5, GRAY),
]


# ---- 2026-12-18 扩二：路径通配符、ConvertTo-Json 深度两篇 ----

# 路径里的 `[ ]` 是通配符：一对灰色方括号，中间朱色点——字符类只收「集合里的
# 一个字符」，命中的从来不是那对括号本身
ICONS["win-glob"] = [
    line(24, 24, 24, 72, GRAY, 5),
    line(24, 24, 36, 24, GRAY, 5),
    line(24, 72, 36, 72, GRAY, 5),
    line(72, 24, 72, 72, GRAY, 5),
    line(60, 24, 72, 24, GRAY, 5),
    line(60, 72, 72, 72, GRAY, 5),
    dot(48, 48, 6, INK),
]

# JSON 的深度截断：一对灰色花括号，腰部一道朱色横线——第三层往下的对象
# 不报错也不丢弃，被压成一行字符串
ICONS["win-json"] = [
    path("M42 16 C38 16 36 19 36 24 L36 40 C36 45 33 48 28 48 C33 48 36 51 36 56 L36 72 C36 77 38 80 42 80", GRAY, 5),
    path("M54 16 C58 16 60 19 60 24 L60 40 C60 45 63 48 68 48 C63 48 60 51 60 56 L60 72 C60 77 58 80 54 80", GRAY, 5),
    line(28, 48, 68, 48, INK, 5),
]


# ---- 2026-12-18 扩三：ConvertFrom-Json 数字类型、csv 空行、Compress-Archive 条目分隔符三篇 ----

# 数字类型：两道灰横杠是等号，一道朱色斜杠把它划掉——打印输出两壳一样，
# -eq 比较却从 True 翻成 False
ICONS["win-jsonnum"] = [
    line(26, 40, 70, 40, GRAY, 6),
    line(26, 56, 70, 56, GRAY, 6),
    line(60, 26, 36, 70, INK, 6),
]

# csv 空行：三条灰数据行，行与行之间夹一道细朱行——漏写 newline='' 多出的
# \r 被读成一行空行，3 行读回 6 行
ICONS["win-csv"] = [
    line(20, 26, 76, 26, GRAY, 5),
    line(34, 37, 62, 37, INK, 3),
    line(20, 48, 76, 48, GRAY, 5),
    line(34, 59, 62, 59, INK, 3),
    line(20, 70, 76, 70, GRAY, 5),
]

# zip 条目分隔符：灰色正斜杠与朱色反斜杠相对——规范用 /、5.1 写 \，
# 一个字节之差，Windows 与 Linux 两种命运
ICONS["win-zsep"] = [
    line(26, 70, 40, 26, GRAY, 6),
    line(56, 26, 70, 70, INK, 6),
]


# ---- 2026-12-04 扩：三个大类的类目图标，加两组篇目图标（学习笔记 9、言 5） ----
import math


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return round(cx + r * math.cos(a), 1), round(cy + r * math.sin(a), 1)


def arc(cx, cy, r, a0, a1, c, w):
    x0, y0 = polar(cx, cy, r, a0)
    x1, y1 = polar(cx, cy, r, a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 > a0 else 0
    return (f'<path d="M{x0} {y0} A {r} {r} 0 {large} {sweep} {x1} {y1}" '
            f'fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>')


def arrow(tip, deg, c, w, size=13, spread=27):
    x, y = tip
    return [line(x, y, *polar(x, y, size, deg + 180 + d), c, w) for d in (-spread, spread)]


# 开源项目 bug 追踪与复现：并排的两版，一条弧线从上一版绕到下一版
ICONS["trace"] = [
    rect(8, 18, 48, 24, 5, GRAY, 5),
    line(18, 30, 40, 30, GRAY, 4),
    rect(8, 54, 48, 24, 5, GRAY, 5),
    line(18, 66, 34, 66, GRAY, 4),
    path("M56 30 C 82 36, 82 60, 58 66", GRAY, 5),
    *arrow((58, 66), 196, INK, 6, size=14),
]

# 人工智能学习笔记（9 篇）：一章一枚
# 00 路线图：一条折线，从起点走到朱色那一格
ICONS["ai00"] = [
    path("M16 76 H38 V52 H60 V28 H80", GRAY, 5),
    dot(16, 76, 5, GRAY),
    dot(60, 28, 5, INK),
]
# 01 概览：四格全景，最后一格是朱的
ICONS["ai01"] = [
    rect(16, 16, 28, 28, 3, GRAY, 5),
    rect(52, 16, 28, 28, 3, GRAY, 5),
    rect(16, 52, 28, 28, 3, GRAY, 5),
    rect(52, 52, 28, 28, 3, INK, 0, INK),
]
# 02 机器学习：坐标里散着点，拟合线穿过它们
ICONS["ai02"] = [
    line(16, 16, 16, 80, GRAY, 5),
    line(16, 80, 80, 80, GRAY, 5),
    path("M26 66 C 44 60, 56 42, 74 30", INK, 5),
    dot(30, 68, 4, GRAY), dot(46, 58, 4, GRAY), dot(62, 44, 4, GRAY), dot(72, 34, 4, GRAY),
]
# 03 深度学习与大模型：一层一层叠上去，最底下一层是朱的
ICONS["ai03"] = [
    path("M48 14 L80 32 L48 50 L16 32 Z", GRAY, 5),
    path("M16 44 L48 62 L80 44", GRAY, 5),
    path("M16 56 L48 74 L80 56", INK, 5),
]
# 04 框架与 PyTorch：一只张量立方体
ICONS["ai04"] = [
    rect(18, 38, 44, 40, 2, GRAY, 5),
    path("M18 38 L34 22 H78 L62 38", GRAY, 5),
    path("M62 38 L78 22 V62 L62 78", GRAY, 5),
    dot(40, 58, 6, INK),
]
# 05 部署与 AI 芯片：一块芯片，引脚四出，核心是朱的
ICONS["ai05"] = [
    rect(28, 28, 40, 40, 4, GRAY, 5),
    line(40, 12, 40, 28, GRAY, 4), line(56, 12, 56, 28, GRAY, 4),
    line(40, 68, 40, 84, GRAY, 4), line(56, 68, 56, 84, GRAY, 4),
    line(12, 40, 28, 40, GRAY, 4), line(12, 56, 28, 56, GRAY, 4),
    line(68, 40, 84, 40, GRAY, 4), line(68, 56, 84, 56, GRAY, 4),
    rect(42, 42, 12, 12, 2, INK, 0, INK),
]
# 06 前沿应用：四头散开，中心是朱的
ICONS["ai06"] = [
    dot(48, 48, 7, INK),
    rect(12, 12, 24, 24, 3, GRAY, 4),
    rect(60, 12, 24, 24, 3, GRAY, 4),
    rect(12, 60, 24, 24, 3, GRAY, 4),
    rect(60, 60, 24, 24, 3, GRAY, 4),
]
# 07 实验指导：烧瓶，液面一道朱
ICONS["ai07"] = [
    line(36, 14, 60, 14, GRAY, 5),
    path("M40 14 V40 L24 68 A 8 8 0 0 0 32 76 H64 A 8 8 0 0 0 72 68 L56 40 V14", GRAY, 5),
    line(31, 62, 65, 62, INK, 5),
]
# 08 附录与术语：一本书，书签是朱的
ICONS["ai08"] = [
    rect(20, 14, 56, 68, 4, GRAY, 5),
    line(32, 14, 32, 82, GRAY, 4),
    line(42, 30, 66, 30, GRAY, 4),
    line(42, 44, 58, 44, GRAY, 4),
    line(42, 62, 52, 62, INK, 5),
]

# 言（5 篇）：一篇一枚
# pi 对比：两只气泡，一只说得多，一只说得少
ICONS["yan-pi"] = [
    rect(6, 18, 36, 28, 7, GRAY, 5),
    path("M16 46 L16 58 L30 46", GRAY, 5),
    line(14, 32, 34, 32, GRAY, 4),
    rect(52, 34, 38, 30, 7, GRAY, 5),
    path("M64 64 L64 78 L78 64", GRAY, 5),
    line(60, 48, 82, 48, INK, 5),
]
# 产品介绍：一张名片，头像那一格是朱的
ICONS["yan-intro"] = [
    rect(20, 14, 56, 68, 5, GRAY, 5),
    rect(28, 22, 18, 18, 2, INK, 0, INK),
    line(52, 26, 68, 26, GRAY, 4),
    line(52, 36, 68, 36, GRAY, 4),
    line(28, 50, 68, 50, GRAY, 4),
    line(28, 62, 56, 62, GRAY, 4),
]
# 自举：一个圈，箭头回到起点
ICONS["yan-boot"] = [
    arc(48, 50, 24, -58, 252, GRAY, 6),
    *arrow(polar(48, 50, 24, 252), -70, INK, 6, size=17, spread=30),
]
# 内联可视化：框里一条折线，末点是朱的
ICONS["yan-viz"] = [
    rect(12, 18, 72, 60, 6, GRAY, 5),
    path("M24 62 L40 48 L54 56 L72 34", GRAY, 5),
    dot(72, 34, 6, INK),
]
# Bot 自治：三层叠着跑，最上面一层是朱的
ICONS["yan-bot"] = [
    rect(14, 58, 68, 16, 4, GRAY, 4),
    rect(14, 38, 68, 16, 4, GRAY, 4),
    rect(14, 18, 68, 16, 4, INK, 5),
]

# ---- 2026-12-14 扩：Qwen4 部署实录与代际对照两篇 ----
# Qwen4 部署实录：左边三小层进右边的高栈，朱色圈出被激活的那一处
ICONS["yan-qwen4"] = [
    rect(12, 16, 28, 20, 3, GRAY, 4),
    rect(12, 40, 28, 20, 3, GRAY, 4),
    rect(12, 64, 28, 20, 3, GRAY, 4),
    rect(56, 16, 28, 68, 3, GRAY, 4),
    line(40, 26, 56, 26, GRAY, 3),
    line(40, 50, 56, 50, GRAY, 3),
    line(40, 74, 56, 74, GRAY, 3),
    ring(70, 36, 6, INK, 4),
    line(64, 50, 76, 50, INK, 4),
    line(64, 60, 76, 60, INK, 4),
]
# 代际对照：旧一代矮、新一代高，朱色箭头从左到右
ICONS["yan-gen"] = [
    rect(10, 20, 24, 56, 3, GRAY, 4),
    rect(62, 12, 24, 72, 3, GRAY, 4),
    line(18, 34, 26, 34, GRAY, 3),
    line(18, 48, 26, 48, GRAY, 3),
    line(18, 62, 26, 62, GRAY, 3),
    line(70, 26, 78, 26, GRAY, 3),
    line(70, 40, 78, 40, GRAY, 3),
    line(70, 54, 78, 54, GRAY, 3),
    line(70, 68, 78, 68, GRAY, 3),
    line(34, 48, 62, 48, INK, 5),
    '<polygon points="62,48 56,44 56,52" fill="#d1603d"/>',
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in ICONS.items():
        (OUT / f"{name}.svg").write_text(wrap(body), encoding="utf-8")
        print(name, (OUT / f"{name}.svg").stat().st_size)


if __name__ == "__main__":
    main()
