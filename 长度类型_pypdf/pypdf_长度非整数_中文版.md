# pypdf 的 `/Length` 不是整数：比较与 `read()` 各报一次 TypeError

PDF 的流用 `/Length` 给出数据字节数，规范要求是整数。坏文件里它可以是字典、名字、布尔、字符串、数组、浮点数，甚至 `null`。在 main（`4b6ca7cb`）上，这些值不会被当成“长度损坏”回退到 `endstream`，而是分两步各抛一个 `TypeError`。作者 phanindrasai27 的 [#4653](https://github.com/py-pdf/pypdf/pull/4653)（标题 `ROB: Fall back to the endstream scan when /Length is not a number`，Fixes [#4652](https://github.com/py-pdf/pypdf/issues/4652)，#4652 是作者 12-15 自己开的 issue）把非整数 `/Length` 一律当成缺失长度处理：非 strict 警告 `/Length is not an integer @pos=…` 并读 `endstream`，strict 抛 `PdfStreamError("Stream length is not an integer")`。评审时的 head 是 `53a5d952`；PR 在 2026-12-31 合入 main（合并提交 `4fcd75e0`，最终 head `2417da17`）。

## 两个 TypeError，两条路径

`_read_stream_data()` 在 `pypdf/generic/_data_structures.py` 里。base 上，取到 `/Length`、解掉 `IndirectObject`、处理完 `None` 之后，它是这么用的：

```python
if length is None:  # if the PDF is damaged
    length = -1
pstart = stream.tell()
...
if length >= 0:
    if length > configuration.maximum_declared_stream_length:
        raise LimitReachedError(...)
    data["__streamdata__"] = stream.read(length)
```

非数字形状（`DictionaryObject`、`NameObject`、`BooleanObject`、`TextStringObject`、`ArrayObject`）落在 `length >= 0` 上，报 `TypeError: '>=' not supported between instances of 'DictionaryObject' and 'int'`（类型名随形状变）。PDF 的 `null` 也一样：代码里的 `length is None` 接住的是 Python 的 `None`，`/Length null` 解出来是 `NullObject`，照样落到比较那一行。

`_read_stream_data` 对长度本来有四层处理：字典里没有 `/Length` 时，strict 报 `Stream length not defined`，非 strict 警告并补 `NumberObject(-1)`；取到的值是间接引用就 `pdf.get_object()` 解一次，解出 `None`（悬空引用）仍归到 `length is None`；之后才是 `length >= 0`。这次新加的判型夹在间接引用与 `length >= 0` 之间，补的是“有值、不是整数”这一格；缺键与 `None` 两条路原本就在。

浮点不在这条路上：`FloatObject` 是 `float` 的子类，`19.0 >= 0` 成立，代码走到 `stream.read(19.0)`，在那里才抛 `TypeError: argument should be integer or None, not 'FloatObject'`。所以同样是“不是整数”，比较那一行和 `read()` 那一行各报各的错。形状矩阵实测（base `4b6ca7cb`，探针 `probe_4653_length.py`）：

| `/Length` | main `4b6ca7cb` | head `53a5d952` |
| --- | --- | --- |
| `<< /NotANumber true >>` | `TypeError: '>=' ... 'DictionaryObject' ...` | `ContentStream`，3 个操作 |
| `/NotANumber` | `TypeError: '>=' ... 'NameObject' ...` | `ContentStream`，3 个操作 |
| `true` | `TypeError: '>=' ... 'BooleanObject' ...` | `ContentStream`，3 个操作 |
| `(12)` | `TypeError: '>=' ... 'TextStringObject' ...` | `ContentStream`，3 个操作 |
| `[1 2 3]` | `TypeError: '>=' ... 'ArrayObject' ...` | `ContentStream`，3 个操作 |
| `null` | `TypeError: '>=' ... 'NullObject' ...` | `ContentStream`，3 个操作 |
| `19.0` / `19.5` | `TypeError: argument should be integer or None, not 'FloatObject'` | `ContentStream`，3 个操作 |

head 的每一行还各打一条 `/Length is not an integer @pos=…` 警告；表里只列结果。`19.0` 与 `19.5` 出自 `probe_4653_float.py`，`-3` 与 `0` 在 base、head 两边都正常。

12-16 的复审（当时 base 还是 `2a69aa1e`，head 是 `43fd06d5` 加测试 `48126d9f`）用一份 17 种形状的矩阵（`probe_4653_matrix.py`）看全了：指向 `19` 的间接 `/Length` 两棵树都精确读 19 字节、无警告；指向悬空对象的间接 `/Length` 两棵树都静默回退（解出 `None`，走旧的 `length is None` 分支）；其余的间接浮点、间接字典、间接 `null` 在 base 仍 `TypeError`、head 回退并各打一条警告。正整数 `19` 与负整数 `-1` 在两棵树上的读取结果逐字节相同。PR 新测试在 base 上 3 条全红、head 3 条全绿；当时全量离线 `pytest tests -m "not samples and not enable_socket"` 是 base 2,659 passed / 1 failed、head 2,662 passed / 1 failed，同一条失败 `tests/generic/test_appearance_stream.py::test_scale_text` 在 base 同样红，是那台机器的既有环境问题，与 PR 无关。`ruff` 与 `mypy` 两棵树都干净。

## 前置检查要对着下一行验

PR 第一版把条件写成 `isinstance(length, (int, float))`。12-16 04:53Z 的行内评论（`discussion_r4940971243`）指出：这仍然放行 `FloatObject`，下一行 `stream.read(length)` 照样抛 `TypeError`；规范这里要的是整数，`isinstance(length, int)` 才能把 `/Length 19.0` 与 `19.5` 送进 `endstream` 扫描。作者 06:42Z 改掉，确认 `FloatObject` 的 MRO 是 `FloatObject, float, PdfObject`，`NumberObject` 是 `int` 的子类、整数长度照旧走原路径；警告文案也从“not a number”改成“not an integer”。08:16Z 的第二条行内评论请他把回归测试参数化到 `19.0` 和 `19.5`，提交 `48126d9f` 补上了。

PR 描述同时留了一句“Nothing changes for a numeric `/Length`, including a `NumberObject`, a `FloatObject`, or an `IndirectObject` that resolves to one.”，与新的 `isinstance(length, int)` 矛盾——FloatObject 已经改走回退。12-16 12:02Z 的会话评论（`issuecomment-7769941699`）请他同步，12:09Z 描述改成“整数照旧、浮点（包括 `19.0`）走回退并带同样警告”。代码里的判型最后是：

```python
if length is None:
    length = -1
elif not isinstance(length, int):
    if pdf is not None and pdf.strict:
        raise PdfStreamError("Stream length is not an integer")
    logger_warning("/Length is not an integer @pos=%(position)d", source=__name__, position=stream.tell())
    length = -1
```

之后的 `length >= 0` 对回退值 `-1` 为假，走 `read_until_regex(b"endstream")`。

## 严格模式与夹具

12-21 维护者 stefan6419846 提了两点：strict 模式下是不是也会发警告；测试能不能不用自己拼 30 行的 PDF，改用现成的夹具。作者在 `e05860db`、`0f04c096` 补上：非整数 `/Length` 在 strict 下与缺 `/Length` 同路，抛 `PdfStreamError("Stream length is not an integer")`（缺长度原本是 `PdfStreamError("Stream length not defined")`），非 strict 才警告并回退。测试改成读 `resources/toy.pdf`（它声明 `/Length 396`），把那个 token 换成 `<< /NotANumber true >>`、`19.0`、`19.5` 三种，另加 strict 用例。作者 12-22 报 `pytest tests/test_generic.py` 222 passed，`tests/test_reader.py` 的 6 个失败全是缺 `sample-files` 检出导致的 `FileNotFoundError`，与这次改动无关。

12-24 Windows CI 红的是这条 strict 测试：`PdfReadError: Broken xref table`，还没走到流。原因是 `toy.pdf` 是纯 ASCII，Windows checkout 的 `core.autocrlf` 给它换成 CRLF，文件每行多一字节，自带的 xref 偏移全错；strict reader 先验 xref 就停了。`6ea1f8d7` 在测试 helper 里把 fixture 的 `\r\n` 归一化回 `\n` 再替换，作者本地把 fixture 转 CRLF 复现了同样的红。仓库没有 `.gitattributes`，这个类问题他留作单独改动。

到 head `53a5d952`（12-24 合并 main），strict 实测：`strict=False` 下字典、`19.0`、`19.5`、`null` 都回退成正常 `ContentStream`；`strict=True` 下这些都抛 `PdfStreamError: Stream length is not an integer`，缺 `/Length` 仍是 `Stream length not defined`；整数 `-3`、`0` 在两边都正常。

`tests/test_generic.py` 最后留下的是 `_create_toy_pdf_with_length` 加三条参数化用例（ids 是 `dict`、`float-integer-value`、`float-fractional-value`）与一条 strict 用例（`match="^Stream length is not an integer$"`）；非 strict 的断言是 `len(reader.pages) == 1`、`reader.pages[0].get_contents()` 是 `ContentStream`，且 `caplog` 里有 `/Length is not an integer`。原先那 30 行的合成 PDF 构造器删掉了。

## 范围与状态

合并后的 diff 只动两个文件：`pypdf/generic/_data_structures.py` +14 行（判型分支与注释），`tests/test_generic.py` +39 行，没有删改。它只改 `_read_stream_data` 的判型，整数 `/Length` 的行为不变；字典、名字、布尔、字符串、数组、`null`、浮点以及解析出浮点的间接引用都落在 `not isinstance(length, int)` 这一条上，走同一条回退。回退不是无界的：`read_until_regex(b"endstream")` 同样拿 `maximum_declared_stream_length` 当上限；超过这个上限的整数仍按原来的 `LimitReachedError` 处理，没有放宽。

评审期间最后一次代码改动是 12-24 的 Windows 夹具修复；12-31 的 `2417da17` 按贡献指南整理测试：helper 改名 `_create_toy_pdf_with_length`，非 strict 用例补上 caplog 断言。随后 stefan6419846 批准，09:48Z 以 `4fcd75e0` 合入 main，#4652 同时关闭。

到 2027-01-02，最新的发行版 7.4.2（2026-12-19）里 `_read_stream_data` 还是 `if length >= 0:` 直接比，修复还没随发行版发出。

**同样是“长度坏了”，先看它在哪一行坏：比较那一行要的是能比的数，`read()` 那一行要的是整数——前置检查若只挡住一半，下一行会替它报错。**

## 复现

五份探针在 `长度类型_pypdf/`，每份都把自己的树根插到 `sys.path[0]` 并打印 `pypdf.__file__`，先核那行路径再信结果：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$base = 'D:\Open-sourse\pypdf\wt\r13-base'   # 4b6ca7cb
$head = 'E:\项目\Note\.yan\长度类型_pypdf\current-head-53a5d952\pypdf-53a5d9523df3d3f4b3a754889336f5a1d85d17c7'
python -B 长度类型_pypdf\probe_4653_length.py $base
python -B 长度类型_pypdf\probe_4653_length.py $head
python -B 长度类型_pypdf\probe_4653_float.py $base
python -B 长度类型_pypdf\probe_4653_float.py $head
python -B 长度类型_pypdf\probe_4653_strict.py $base
python -B 长度类型_pypdf\probe_4653_strict.py $head
python -B 长度类型_pypdf\probe_4653_strict_float.py $base
python -B 长度类型_pypdf\probe_4653_strict_float.py $head
python -B 长度类型_pypdf\probe_4653_matrix.py $base
python -B 长度类型_pypdf\probe_4653_matrix.py $head
```

`probe_4653_length.py` 是字典、名字、布尔、字符串、数组、`null` 六种形状，`probe_4653_float.py` 是 `19.0`、`19.5` 与 `-3`、`0`，`probe_4653_strict.py` 是 strict 下的字典、`null` 与缺失，`probe_4653_strict_float.py` 是 strict 下的两个浮点，`probe_4653_matrix.py` 是 17 种形状的全表（含间接引用，并记下每条警告）。head 的源码是 GitHub 的 head tarball 解到 `.yan\长度类型_pypdf\current-head-53a5d952\` 的；base 是 `wt\r13-base`（4b6ca7cb）。合并提交 `4fcd75e0` 的 `_read_stream_data` 与这个快照逐行相同；把 `$head` 换成 `.yan\长度类型_pypdf\current-head-4fcd75e0\pypdf-4fcd75e0` 重跑五份探针，除打印的 `pypdf` 路径外输出相同（`runs/*-merged.txt`）。

`probe_4653_length.py` 在 base 上的六行是这样的（省掉首行 `pypdf from:`）：

```text
dict     FAIL TypeError: '>=' not supported between instances of 'DictionaryObject' and 'int'
name     FAIL TypeError: '>=' not supported between instances of 'NameObject' and 'int'
bool     FAIL TypeError: '>=' not supported between instances of 'BooleanObject' and 'int'
string   FAIL TypeError: '>=' not supported between instances of 'TextStringObject' and 'int'
array    FAIL TypeError: '>=' not supported between instances of 'ArrayObject' and 'int'
null     FAIL TypeError: '>=' not supported between instances of 'NullObject' and 'int'
```

head 上六行都是 `OK  contents=ContentStream ops=3`，每条前面多一行 `/Length is not an integer @pos=…`，`@pos` 是流里的字节位置（依次 254、243、236、236、239、236），不是长度本身。`probe_4653_float.py` 在 base 上 `19.0` 与 `19.5` 抛 `TypeError: argument should be integer or None, not 'FloatObject'`，在 head 上四行全 `OK`（含 `-3`、`0`）。`probe_4653_strict.py` 也与正文对上：head 的 `strict=False` 三行全是 `OK ContentStream`，`strict=True` 的 `dict`、`null` 两行是 `FAIL PdfStreamError: Stream length is not an integer`、`missing` 行是 `Stream length not defined`；base 上 `dict`、`null` 两行两种模式都停在 `TypeError`。`probe_4653_strict_float.py` 里 head 的 `False` 两行是 `OK ContentStream 3`、`True` 两行是 `FAIL PdfStreamError Stream length is not an integer`，base 四行全是 `TypeError`。`probe_4653_matrix.py` 在 head 上 17 种形状全 `ok`，`warns=[]` 的只有 `int 19`、`negative int -1`、`indirect->19` 与 `indirect dangling` 四行，其余每行一条 `/Length is not an integer` 警告；base 的 17 行里 `ok` 的只有同样四行，其余十三行全是 `TypeError`。

上游：`py-pdf/pypdf`，[#4653](https://github.com/py-pdf/pypdf/pull/4653)，父提交 [`d203d848`](https://github.com/py-pdf/pypdf/commit/d203d848c338aecf70806b852a69a1d2096dc7e1)，合并提交 [`4fcd75e0`](https://github.com/py-pdf/pypdf/commit/4fcd75e0010de3770d3f0b12f0eab0ea0e19e389)。
