# /Indexed 图像：五张小图，四版 pypdf 对照

`/Indexed` 颜色空间用一个查找表把像素值映射成颜色。7.2.0 的安全修复（#4532）把查找表的 `hival` 限到 255，并把调色板转换搬进一个辅助函数。搬完之后有两处不对：一份 `hival` 999、base 认不出的图让 `page.images[0]` 抛 `ValueError: illegal image mode`；一份 base 为 `/DeviceCMYK` 的合法图从 PNG 变成未压缩 TIFF，`Im0.png` 190 字节变成 `Im0.tif` 12,428 字节。这个 demo 用四份固定提交的 `pypdf` 各造同样的五张 PDF，再把它们读回来，看每一版给出什么。

同一个 `probe.py` 在四份源码下各跑一遍，造出的 PDF 与读数都出自当次导入的那一份；四列放在一起，就能看出两个问题是各自独立合入的。

## 跑法

只需要 Python 3.9+，不需要装 pypdf，也不联网：

```text
python -B run.py          # 打印对照表
python -B run.py --test   # 逐格断言，全部通过打印 ALL PASS，退出码 0
```

输出五案 × 四版：

| case | 7.1.1 | 7.2.0 | #4550 后 | #4558 后 |
| --- | --- | --- | --- | --- |
| `unknown-base` | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| `nested-indexed` | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| `empty-lookup` | `ValueError` | `ValueError` | `ValueError` | PNG 68 B |
| `cmyk-base` | PNG 190 B | TIFF 12,428 B | PNG 190 B | PNG 190 B |
| `rgb-base` | PNG 71 B | PNG 71 B | PNG 71 B | PNG 71 B |

五个用例：

1. `unknown-base`：`/Indexed` 的 base 写成 pypdf 不认识的 `/SomethingUnknown`，`hival` 999；
2. `nested-indexed`：base 本身又是一个 `/Indexed`，`hival` 999；
3. `empty-lookup`：查找表是空字节串，`hival` 1；
4. `cmyk-base`：base 为 `/DeviceCMYK`、64×64、四色查找表的合法图；
5. `rgb-base`：base 为 `/DeviceRGB`、四色查找表的合法图，作对照。

表中的 `error` 是访问 `page.images[0].name` 时抛出的异常，正文里写作 `ValueError: illegal image mode`。

## vendor 来源

| 目录 | 提交 | 说明 |
| --- | --- | --- |
| `vendor/pypdf-711/` | `47cc06bdcc86b86754d477e041d6bc069e233a59` | 7.1.1 发行版 |
| `vendor/pypdf-720/` | `23829a7a81026242e45f90639ad0fdfdef6de9ee` | 7.2.0 发行版（含 #4532） |
| `vendor/pypdf-cmykfix/` | `13df9dd2d302399662c00d0c87eed9f5b7b7f742` | PR #4550 的合并提交 |
| `vendor/pypdf-merged/` | `075b6ed22591ad4ea7f12a5dbf6ff5f25de135ef` | PR #4558 的合并提交 |

四份都是从 GitHub 的 codeload tarball 解出的完整 `pypdf/` 包，未改动任何文件；完整哈希与文件数见 `provenance.json`。上游许可证随附在 `LICENSE`（pypdf 的 BSD 许可）。

`probe.py` 只把给定 vendor 路径放进 `sys.path`，导入后断言 `pypdf.__file__` 落在 vendor 里，并写 PDF 到 `cases/` 下；不读网络，也不碰本机已装的 pypdf。
