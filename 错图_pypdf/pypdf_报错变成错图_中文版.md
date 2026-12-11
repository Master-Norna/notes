# 报错变成了错图：pypdf 只展开了数据，没展开图片路径

一份 8×8 的 JPEG，`/Filter` 写成缩写 `/DCT`，main 上一打开就抛 `DeprecationError`；[#4622](https://github.com/py-pdf/pypdf/pull/4622) 让它能读了。图片抽出来是一张 218 B 的 PNG，第一个像素 (255, 216, 255)。同一段 JPEG 数据，`/Filter` 写成全名 `/DCTDecode`，得到的是 632 B 的 JPEG 和 (10, 20, 30)。

我第一遍读这个 PR，结论是「未发现可确认的缺陷」。

## 第一遍验的

`/DCT` 这类缩写按 ISO 32000-2 的 Table 92 只允许出现在内联图像里，写在普通流上不合规。pypdf 7.0 起对这种写法一律抛 `DeprecationError`，#4622 的目的就是让 `strict=False` 下能读：它给流加一个 `_accept_filter_abbreviations` 标记，读数据前把 `/Filter` 里的缩写映射成全名。

这类文件不是凭空造的。PR 引的 `issue10175.pdf` 来自 pdf.js 的测试样本，6.x 能读，7.0 拒绝缩写之后就报错。那一轮改动的讨论在 #4371，维护者定的口径是：公开的 `decode_stream_data()` 继续拒绝缩写，只在读取路径上先做映射。

我按这条线验了一遍：

- 7 个缩写（`/Fl`、`/A85`、`/AHx`、`/LZW`、`/RL`、`/CCF`、`/DCT`）都能解码，映射表与 `FilterTypeAbbreviations` 一一对应，不多不少。32000-2 Table 92 列的恰好是这 7 个，`/Br` 不在表里——`constants.py` 里 `BrotliDecode` 的注释写着 `abbreviation: Br`，那是既有问题，与本 PR 无关。
- xref 流与对象流也顺手修好了：把 `resources/bytes.pdf` 里 `/Type /XRef` 那一段的 `/Filter` 等长替换成 `/Fl`，main 打开报 `PdfReadError: Trailer cannot be read`，PR 上正常打开并抽出文本。作者在 #4371 里点名过 xref 流，PR 却没有对应测试。
- 边界都交回原来的路径：空流、`/Filter null`、`/Filter` 不是数组、数组里含间接引用、过滤器数超过 `stream_filters_maximum_length`，要么与 main 同结果，要么保持原来的 `LimitReachedError`。
- 标记的传递也看了一遍：clone、replicate、`flate_encode` 三处各复制一次 `_accept_filter_abbreviations`，写回路径不会忽然又抛。
- `ruff check .`、`mypy pypdf` 干净，`test_filters.py -k abbreviation` 三条全过。

这些都没错。错在我把「能解码」当成了这条路的全部。

## 解码只是第一条路

补丁改的是 `EncodedStreamObject.get_data()`（`pypdf/generic/_data_structures.py:1463`）：

```python
source = _expand_filter_abbreviations(self) if self._accept_filter_abbreviations else self
decoded.set_data(decode_stream_data(source))
```

它保证 `decode_stream_data()` 拿到的字典里没有缩写。图片路径读的不是解码后的数据，而是对象自己的字典。`pypdf/generic/_image_xobject.py:900`：

```python
filters = x_object.get(StreamAttributes.FILTER, NullObject()).get_object()
last_filter = filters[-1] if filters and isinstance(filters, list) else filters
```

`last_filter` 拿到的是 `/DCT`。下面一长串分支认的是 `/DCTDecode`（939 行）、`/FlateDecode`（913 行）这些全名，`/DCT` 一个都不匹配，落到 979 行的 else——那是给「没有过滤器」的图片准备的，把数据当原始样本逐像素铺开。

DCTDecode 在 pypdf 里不解码，JPEG 字节原样交出去。于是 `FF D8 FF` 这三个字节成了第一个像素的 RGB 分量。218 B、255/216/255，都是这么来的。`_apply_decode`（990 行）拿的也是同一个 `last_filter`，色彩反转之类的处理同样没走到。

图片这条链是「先取字节，再决定怎么解释字节」：`page.images` 把 XObject 交给 `_xobj_to_image()`，它先调 `get_data()` 拿到解码后的字节，再按 `last_filter` 选解释方式。展开缩写只改了前半段。后半段仍按字典里的名字分派，而字典没被改过——补丁特意用的是浅拷贝，原对象的 `/Filter` 保持原样。数据层与解释层看到的是两份不同的字典，这就是断点。

浅拷贝这个选择本身没错：写回时原文件的 `/Fl` 不能被悄悄改掉，否则「只是读一下」就改了文件字节。问题不在拷贝，在于拷贝只交给了 `decode_stream_data()`，没有交给后面判分支的人。

`/Fl` 加 `/Indexed` 是同一件事的另一个样子：`/Fl` 不进 FlateDecode 分支，索引字节被当样本，出来 `P` 模式、索引 0/1；全名 `/FlateDecode` 才会按调色板还原成 `(255, 0, 0)` 与 `(0, 255, 0)`。

| 输入 | main | #4622 |
| --- | --- | --- |
| `/DCT`，8×8 JPEG | `DeprecationError` | 218 B PNG，像素 (255, 216, 255) |
| `/DCTDecode`，同一段数据 | 632 B JPEG，(10, 20, 30) | 同左 |
| `/Fl`，`/Indexed` 两色 | `DeprecationError` | `P` 模式，索引 0/1 |
| `/FlateDecode`，同一个调色板 | RGB (255, 0, 0) / (0, 255, 0) | 同左 |

复现只要两条命令，各指向一棵树：

```powershell
$env:PYTHONPATH='E:\Open-sourse\pypdf\wt\main-clean'; python probe_4622_dct_data.py
$env:PYTHONPATH='E:\Open-sourse\pypdf\wt\4622';       python probe_4622_dct_data.py
```

base 打出来是 `DCT DeprecationError The filter name /DCT is deprecated and has been removed in pypdf 7.0.0`；head 打出来是 `DCT name: Im1.png data head: b'\x89PNG\r\n\x1a\n' len: 218 pixel: (255, 216, 255)`。脚本三十几行：造一份一页 PDF，抽 `page.images[0]`，打印名字、前八个字节、长度与第一个像素。`/DCTDecode` 的对照也在同一个循环里，改一个字符串而已。

## 这条评论的分寸

输入不合规，这是事实，但它也是这个 PR 存在的理由。作者要容忍的正是这类文件，图片也是流的一种。要说的不是「文件不合法所以不管」，而是「**你要容忍的那批文件里，有一半的读取路径没跟上**」。

另一半要分开：`/Fl` 落在 `/Indexed` 图上，6.x 就已经出错；`/DCT` 是 7.0 拒绝缩写之后的新账。两条混成一句，会把这个 PR 说成制造回归，不成立。

写回是另一回事。作者明确选择保留原文件的 `/Fl` 字节，`PdfWriter` 写出来的还是那份不合规的 `/Filter`。读取时容忍、写回时原样，两件事分开，这条我没提意见。

所以发出去的评论只说三件事：图片路径读的是未展开的字典，两个对照实验的字节数与像素，建议把 `last_filter` 与 `lfilters` 过同一张映射表。没有要求作者重写，也没提重构。

评论落在 `filters.py` 新增的那段映射表上，行内锚点是 diff 的新增行。发出去时 PR 还开着，作者没有再回，只有一条 eyes 反应。

## 一个字段有几条读路径

第二遍是从一句搜索开始的：在仓库里搜 `StreamAttributes.FILTER`，看哪些地方读它。除了 `get_data()`，别处也读，图片路径上就有一处。这个搜法比读 diff 可靠——diff 只显示改了什么，不显示没改什么。

`/Filter` 在这个补丁里有四处经手：`get_data()` 用它决定展开、`decode_stream_data()` 拿展开后的结果解码、`_xobj_to_image()` 用它选分支、`_apply_decode()` 拿同一个 `last_filter` 再决定色彩反转。前两处改了，后两处没动。

容忍一种输入时，先把读同一个字段的函数列全，再决定改哪几处。这个清单不长，**漏一处，「能读」就变成「读错」**。

第二遍只改了一个做法：不比「有没有抛异常」，比输出本身。`/DCT` 与 `/DCTDecode` 各跑一遍，比字节数、比第一个像素。**异常没了是 PR 的意图，像素对不对才是结果**。

第一遍的功课都做在「解码」这条路上，结论也就只覆盖了那条路。
