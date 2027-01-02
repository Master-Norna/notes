# pypdf 7.2.0 的 /Indexed 图：hival 999 抛 ValueError，CMYK base 变成 12,428 B 的 TIFF

一份 64×64 的 `/Indexed` 图，base 是 `/DeviceCMYK`，查找表四色十六字节。pypdf 7.1.1 读出来是 `Im0.png`，190 字节；7.2.0 读出来是 `Im0.tif`，12,428 字节，未压缩。另一份 base 认不出的 `/Indexed` 图，`hival` 写成 999，7.2.0 里 `page.images[0].name` 直接抛 `ValueError: illegal image mode`，同一份文件在 7.1.1 里是 `Im0.png`，68 字节。

两处都来自 7.2.0（2026-11-26 发布）的安全修复 #4532。11 月 30 日两个后续修复合进 main；截至 12 月 1 日最新的发行版仍是 7.2.0，退到 7.1.1（`pip install pypdf==7.1.1`）可以避开这两处。

PDF 里的 `/Indexed` 颜色空间是一行数组，`base` 是底下的颜色空间，`hival` 是最大索引，后面跟查找表：

```text
/ColorSpace [/Indexed /DeviceCMYK 3 <00000000 FF000000 80402010 000000FF>]
```

`hival` 3 表示查表有 4 个条目，每个条目 4 个字节（CMYK）。开头那份读不出来的图，就是把第 2 个元素换成 pypdf 不认识的名称，`hival` 写成 999。base 本身又是一个 `/Indexed` 的文件长这样：

```text
/ColorSpace [/Indexed [/Indexed /DeviceRGB 1 <000000FFFFFF>] 999 <00FF>]
```

内层给了两个 RGB 颜色，外层却声称有 1000 个索引。

## #4532 搬了代码，也加了上限

7.2.0 的发行说明把 #4532 列在 Security 一栏：Limit size of indexed color space lookup tables。查找表的长度由文件里的 `hival` 算出来，`hival` 是文件里给的整数；把它限到 255（注释引 ISO 32000-2 的 8.6.6.3），一份声称 `hival` 999 的文件就不会再要求一千个条目。同一笔改动还把 `_handle_flate()` 里处理调色板的七十来行内联代码搬进新函数 `__handle_flate__valid_mode()`：

```python
is_hival_limited = isinstance(hival, (int, float)) and hival > 255
if is_hival_limited:
    hival = 255
```

查找表要求正好 `(hival + 1) * nb` 字节，`nb` 是 base 每个颜色值的字节数。搬运的时候，这条公式被用了两次：一次截断，一次检查。#4532 自带的测试只覆盖了 `hival` 超限、base 合法的组合。

## 0 != 0

读图的入口是 `page.images`，它把每个图像 XObject 交给 `_xobj_to_image()`；后者算好模式、过滤器和颜色空间，`/FlateDecode` 的交由 `_handle_flate()`。两处脱节都出在 `_handle_flate()` 与它调用的新函数之间。

`nb` 由 base 的模式查一张表得到：

```python
nb, conv, mode = {
    "1": (0, "", ""),
    "L": (1, "P", "L"),
    "P": (0, "", ""),
    "RGB": (3, "P", "RGB"),
    "CMYK": (4, "P", "CMYK"),
}[_get_image_mode(base, 0, "")[0]]
```

base 是 pypdf 不认识的名称时，`_get_image_mode` 的名字表里没有它，退回按分量数取值，`mode_values` 是 `["1", "L", "P", "RGB", "CMYK", "2bits", "4bits"]`。**同一个 base，两条路问的分量数不同**：算图像模式时（`_get_mode_and_invert_color`，单色图配一个不是 Gray 的颜色空间就传 2）落在 `mode_values[2]`，也就是 `P`；算 `nb` 时问的是 0 个分量，落在 `mode_values[0]`，也就是 `1`。两条路在上面那张表里的 `nb` 都是 0。base 本身又是一个 `/Indexed` 时，结果相同。

![同一个 base 被问了两次：图像模式按 2 个分量落到 P，nb 按 0 个分量落到 1；两边 nb 都是 0，hival 加一乘零截出空表，0 != 0 通过检查，putpalette 在已转成 RGB 的图上抛错](assets/indexed-lookup.png)

于是 `hival` 被压到 255 之后，截断那一行把查找表截成空，紧接着的检查用同一个乘积，也一起归零：

```python
lookup = lookup[: (hival + 1) * nb]    # hival 已改成 255，nb 是 0，切片长度为 0
if len(lookup) != (hival + 1) * nb:    # 0 != 0，检查通过
    logger_warning("Invalid Lookup Table in %(obj_as_text)s", source=__name__, obj_as_text=obj_as_text)
    lookup = None
```

一个空字节串被当成合法调色板。走到 `putpalette()` 之前，`_convert_image(image=img, mode=conv)` 已经把 P 模式的图转成 RGB（`conv` 也是空串，Pillow 的 `convert("")` 给 RGB），RGB 图不能挂调色板：

```text
ValueError: illegal image mode
```

空调色板本身在 P 模式上并不报错——错在调色板还没挂上去，图已经换了个模式。7.1.1 里没有截断这一步，同一份文件是 `len(2) != (999 + 1) * 0`，`2 != 0` 为真，查找表在警告后被丢掉，图照常读出来，只是没有那张表。**截断和检查共用同一个乘积，乘积为 0 时两边一起归零，检查就失去了对象。**

空查找表这条在 7.1.1 里也读不出来：`hival` 1、查找表 0 字节，`0 != 0` 同样为假，同样走到 `putpalette()`。这是既有的错误，不随 7.2.0 来。#4558 的描述里，2 位和 4 位的 `/Indexed` 图也走这条：`_expand_low_bit_samples()` 先把它们展开成 P 图，再落到同一个空调色板上。

## 图是 RGB，容器还是 CMYK

同一处重构的另一半在返回值上。`__handle_flate__valid_mode()` 把 CMYK 调色板手工转成 RGB、写进图，然后返回转换后的图：

```python
return _convert_image(image=img, mode="L" if base == ColorSpaces.DEVICE_GRAY else "RGB")
```

`mode` 留在了函数里面。外层的 `_handle_flate()` 仍用它自己的 `mode` 选容器：`if mode == "CMYK":` 时 `image_format = "TIFF"`、`extension = ".tif"`。像素是 RGB，文件名和容器按 CMYK 走：PNG 的 190 字节变成 12,428 字节的未压缩 TIFF——64 × 64 像素、每像素三个字节就是 12,288，加上 140 字节的 TIFF 头与标签。7.1.1 里这段代码是内联的，`mode = "RGB"` 改的就是 `_handle_flate()` 的局部变量，所以出来是 PNG。

## 两个修复，两处独立的伤

11 月 30 日两个修复先后合并：#4550 在 12:05 UTC，把返回值和 `mode` 一起交出来；#4558 在 12:40 UTC，改的是 `nb` 那处守卫。7.2.0 发布于 11 月 26 日，到修复合并隔了四天。#4558 的合并提交，其父提交正是 #4550 的合并提交 `13df9dd`，所以两个修复可以叠在一棵树上逐格看。

demo 的第三列只修了前者：CMYK 那格回到 PNG 190 字节，另外三格空查找表照旧抛错。第四列两处都修好，五格全过。

| 用例 | 7.1.1 | 7.2.0 | #4550 后 | #4558 后 |
| --- | --- | --- | --- | --- |
| base 认不出，hival 999 | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| base 是另一个 `/Indexed`，hival 999 | PNG 68 B | `ValueError` | `ValueError` | PNG 68 B |
| 空查找表，hival 1 | `ValueError` | `ValueError` | `ValueError` | PNG 68 B |
| `/DeviceCMYK` base，64×64 | PNG 190 B | TIFF 12,428 B | PNG 190 B | PNG 190 B |
| `/DeviceRGB` base，合法查找表 | PNG 71 B | PNG 71 B | PNG 71 B | PNG 71 B |

前三行的图都是 2×1，压缩后只有几十字节；体积差在第四行那份 64×64 的图上才显出来。

## 修法

\#4558 只改了守卫的条件：

```python
-    if img.mode == "1" and nb == 0:
+    if nb == 0:
```

原来的注释写的是「两色查找表每个颜色至少要一个字节，但 base 解析成了 1 位图或调色板图」。守卫却只拦 `mode 1`，P 模式的图和认不出的 base 同样让 `nb` 为 0，没人接。改成只看 `nb`，所有模式都走这条警告、跳过 `putpalette`——零宽的查找表本来也套不到任何图像模式上。修复后读同一份文件，日志变成：

```text
Cannot apply lookup for base /SomethingUnknown to image with mode P. Please share PDF with pypdf dev team
```

图照常出来。7.2.0 里能对上的信号是另一条：日志先报 `hival 999 of /Indexed color space exceeds the maximum of 255 ... Ignoring additional lookup entries`，随后抛 `ValueError`，就是这条。

\#4550 把 `mode` 从函数里带出来：

```python
return _convert_image(image=img, mode="L" if base == ColorSpaces.DEVICE_GRAY else "RGB"), mode
```

`_handle_flate()` 接住它，用这个 `mode` 决定 `image_format` 和 `extension`。无效查找表、1 位图、认不出的 base 保持原来的模式和容器。

两处都只动 `pypdf/generic/_image_xobject.py`，合计 11 行新增、6 行删除，其余是测试。#4558 带了两个回归测试，分别断言未知 base 与空查找表都只留警告、图能读出来。7.2.0 之前 `/Indexed` 图的处理是内联的，搬运时把「改局部变量」换成了「返回一个值」，两处脱节都出在这个边界上。

## 自查

手上的 PDF 读图报这个错，先看日志有没有 `hival ... exceeds the maximum of 255`——有，就是这份文件带着超限的 `/Indexed`。逐页试一遍：

```text
python -c "import pypdf;print([p.images[0].name for p in pypdf.PdfReader('in.pdf').pages])"
```

7.2.0 上这一步会在第一张这样的图上抛 `ValueError`；换 7.1.1 就能读出来，只是那张调色板被丢掉，颜色按没有调色板的样子渲染。`hival` 不超过 255 的合法文件不受影响：不截断，长度检查照旧。

## 复现

工程在 `调色板查找_pypdf/调色板查找_demo/`，`python -B run.py --test` 约 2 秒：五份 PDF 各在四份固定提交的源码下构造、读回（Windows，Python 3.12.14，Pillow 12.3.0）。四份快照只取 `pypdf/` 包各 60 个文件，`probe.py` 把 vendor 路径放进 `sys.path`，本机装没装 pypdf 不影响结论。

五份 PDF 都是库自己写的：`PdfWriter` 建页，`DecodedStreamObject` 加一个 `/FlateDecode` 的图像 XObject。读的时候走 `page.images[0].name`，和读者拿到的入口一致；表里 `ValueError` 那格是访问 `.name` 时抛出的异常类型，完整消息是 `ValueError: illegal image mode`。

上游：`py-pdf/pypdf`，[#4550](https://github.com/py-pdf/pypdf/pull/4550) 与 [#4558](https://github.com/py-pdf/pypdf/pull/4558)，父提交 [13df9dd](https://github.com/py-pdf/pypdf/commit/13df9dd2d302399662c00d0c87eed9f5b7b7f742)，合并提交 [075b6ed](https://github.com/py-pdf/pypdf/commit/075b6ed22591ad4ea7f12a5dbf6ff5f25de135ef)。
