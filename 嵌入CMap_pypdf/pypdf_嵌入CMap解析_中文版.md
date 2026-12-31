# pypdf 嵌入 CMap：codespace 有值，mappings 却是空的

Type 0 字体可以把编码表直接嵌在 `/Encoding` 里（ISO 32000-2 §9.7.6）。下面是 #4379 使用过的 CMap 片段：

```text
1 begincodespacerange
<0000> <FFFF>
endcodespacerange
1 begincidrange
<0000> <FFFF> 0
endcidrange
```

2026-12-31 在 #4611 的 head `264adf30` 上调用 `_parse_embedded_cmap`，得到：

```text
{'codespacerange': {b'\x00\x00': b'\xff\xff'}, 'mappings': {}}
```

代码空间范围已经读出来，映射表却空了。这个空字典对应两种不同的失败：一种是这一版解析器的语法范围，`/Encoding` 常见的 CID 映射不在这步里；另一种是状态机的缺陷，缺一个 `endcodespacerange` 会把后面的 bfchar 段一起吞掉，后者在 `8d46681` 修掉了。

结果用 `264adf303bd25ead539cf43a3739b21ecc4901e5` 重跑；`ee5aec81`（12-17）与 `471417be`（12-18）是评审快照，只作修复前后对照。

## 语法范围：只认 bfchar/bfrange

`_parse_embedded_cmap` 把流交给 `_parse_cmap_lines`，再由 `process_cm_line` 识别 `beginbfchar`／`beginbfrange`。Type 0 的 `/Encoding` 常见写法却是 `begincidrange`／`begincidchar`，它们把字符码映射到 CID；`usecmap` 操作符也不会被当成继承指令。当前源码里 `_parse_embedded_cmap` 的 docstring 写得很直白：只解析这一 step 需要的 bfchar/bfrange 段，cidchar、cidrange 与 usecmap 操作符留给 codec integration。

`begincidchar` 同样返回空 mappings。`usecmap` 要单独看：探针在它后面放一段 `beginbfchar`，返回 `{b'A': 'A'}`，这是后面那段 bfchar 的结果，不是 usecmap 生效。

两种写法要分开：`/UseCMap` 是流字典里的条目，当前实现沿着这条链迭代，父 CMap 先应用、子 CMap 覆盖，`seen` 集合挡住环；`usecmap` 是 CMap 正文里的一行操作符，`process_cm_line` 没有处理它，那一行等于空过。映射的键保留为原始字节，`<41>` 与 `<0041>` 不会被折成同一个。

这个范围不是漏掉的。PR 最初把解析、Type 0 接线和 `/W` 宽度处理放在一起，700 多行；12-08 评审要求拆开，PJBrs 建议先把嵌入 CMap 解析成字典、复用 `/ToUnicode` 的辅助函数，于是 PR 缩成单步。12-17 的评论（`discussion_r4962440187`）问的是 cidchar/cidrange 是否留作后续，作者确认后把范围写进了 docstring；同一条评论里也报了下节那个缺结束标记的问题。12-17 的评审记录把这条列为该轮唯一的实质意见，同轮 PJBrs 的四条已在此前落实。

上面这条链的后果就是 #4379 报的：Type 0 字体的 `/Encoding` 是嵌入 CMap 流时，`_parse_encoding` 只认预定义 CMap 的名字，流会落回 `StandardEncoding`，两字节字符码被拆成一字节读，`extract_text()` 在每个字符前多出一个 NUL。

嵌入 CMap 的解析是接线前的第一步；这一步的测试集中在 `tests/test_cmap.py`：`keeps_codes_of_different_lengths` 断言 `<41>` 与 `<0041>` 分成 `b'A'` 与 `b'\x00A'` 两个键，`follows_use_cmap`、`resolves_indirect_use_cmap`、`stops_at_use_cmap_cycle` 与 `ignores_non_stream_use_cmap` 管 `/UseCMap` 的几种走向，`missing_endcodespacerange_keeps_bfchar_section` 钉住下面那个状态机修复。PR 描述里还有两个变异：把 `/UseCMap` 链的应用顺序反过来，`follows_use_cmap` 失败；跳过规范化，新的解析测试失败。

## 状态机：少一个结束标记，后续行被吞掉

第二种失败在 `_parse_cmap_lines` 的状态上。它用 `in_codespace_section` 记录还在不在 codespace 段：在 `ee5aec81` 中，遇到 `begincodespacerange` 后若没有 `endcodespacerange`，后面每行都走 `_parse_codespace_range_line` 并 `continue`；`beginbfchar` 及其映射行被当成 codespace 数据丢掉。

把输入改成：

```text
1 begincodespacerange
<0000> <FFFF>
1 beginbfchar
<41> <0041>
endbfchar
```

`ee5aec81` 返回空 mappings，并提示 `Skipping invalid codespace range b'41   0041'.`。`8d46681` 在 `_parse_cmap_lines` 里加了一个复位：仍在 codespace 段时，如果这一行含有后续 section 的关键字（`beginbfchar`、`beginbfrange`、`begincidchar`、`begincidrange`、`usecmap`），先把 `in_codespace_section` 置回 false，再把这一行交给 `process_cm_line`：

```python
if any(marker in line for marker in _CMAP_SECTION_STARTS):
    # A missing endcodespacerange must not swallow the
    # sections that follow it.
    in_codespace_section = False
```

`471417be` 与当前 `264adf30` 都返回：

```text
{'codespacerange': {b'\x00\x00': b'\xff\xff'}, 'mappings': {b'A': 'A'}}
```

| 输入 | `ee5aec81` | `471417be` / `264adf30` |
| --- | --- | --- |
| `begincidrange`（#4379 片段） | 空 mappings | 空 mappings |
| `begincidchar` | 空 mappings | 空 mappings |
| `usecmap` 操作符 + bfchar | `{b'A': 'A'}`（来自 bfchar） | 同左 |
| 缺 `endcodespacerange` + bfchar | 空 mappings + 警告 | `{b'A': 'A'}` |

同一轮里，共用的行循环还有几处连带变化：`/ToUnicode` 走同一套行解析后，`%` 行内注释会被剥掉；评审时拿一份带 `%` 注释的 `/ToUnicode` CMap 对照，base 打 3 条 broken-line 警告，head 干净返回 `{'\x01': 'A'}`。`/UseCMap` 的解析从递归改成带 `seen` 的迭代，链上有环也不会绕不出来。codespace 行的端点校验也在同一轮里做了：`_parse_codespace_range_line` 逐对取 token，查 `_check_token_length`、两端等长与 `low <= high`，像 `<41> <0041>` 这样一字节对两字节的会被拒并发 `Skipping invalid codespace range`，就是上一节那条警告的来源。

## 修法与范围

`8d46681` 修的是状态机，不是把 cidchar/cidrange/usecmap 补成完整语法。当前 head 的 docstring 仍把这三种留给 codec integration；PR 描述也把 cidchar/cidrange 与 `usecmap` 操作符列为尚未处理。这一步的覆盖面到 bfchar/bfrange 为止。

接线是另一层：在当前源码检索中，`_parse_embedded_cmap` 只有定义和测试调用，`_parse_encoding` 没有接入它。PR 描述里也写了不改 `_parse_encoding`，Type 0 接线与 issue 的 `/W` 宽度处理都是后续 PR；#4379 的文本提取路径没有变，issue 仍 OPEN。PR 描述首行还写着 `Closes #4379`，12-18 的评审留言已经请作者同步这句。

在 `471417be` 上本地跑过 `tests/test_cmap.py` 与 `tests/generic/test_font.py`：128 passed、29 deselected；`ruff` 与 `mypy` 干净，当时 head 的 CI 19 项全绿。返回的 codespace 范围目前只是解析出来，怎么用它由后面的 codec 决定。

## 后来的 head

12-22 的提交把嵌入 CMap 的取数改成不解缓存（`_get_data_without_caching()`），并保持主字体流的行为不变。12-29 的 `6ea6bcda` 补了一个回退：`/ToUnicode` 指向不存在的间接对象时，之前的 head 在 `_parse_to_unicode` 里只判了 `None`，悬空的 `IndirectObject` 会让 `crazyones.pdf` 这类文件的文本变乱；改成 `is_null_or_none(...)` 并加了回归测试，断言 `The Crazy Ones` 能干净抽出。12-30 的 `264adf30` 合入 main，作者在 PR 下写 18 条 review thread 全部 resolved、可合并。到 12-31，PR 仍 OPEN，尚无合并提交。

**同样的空 `mappings`，一个来自没实现的语法，一个来自被吞掉的段；分清之后才知道该等后续 PR，还是该修状态机。**

## 复现

探针原样放在 `probe_4611_cid_check.py`。在 Note 仓库根目录，先指向当前 head 的源码目录（本次临时副本在 `.yan/`），再运行：

```powershell
$env:PYTHONPATH = 'E:\项目\Note\.yan\嵌入CMap_pypdf\current-head-264adf30\pypdf-264adf303bd25ead539cf43a3739b21ecc4901e5'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B 嵌入CMap_pypdf\probe_4611_cid_check.py
```

第一行 `pypdf:` 必须指向该目录下的 `pypdf/__init__.py`，才能确认没有误 import site-packages。把 `PYTHONPATH` 改成 `D:\Open-sourse\pypdf\wt\r5-4611`（`ee5aec81`）或 `D:\Open-sourse\pypdf\wt\r6-4611`（`471417be`）可重跑旧快照；`ee5aec81` 的缺结束标记项仍空，`471417be` 起已恢复。

上游：`py-pdf/pypdf`，[#4611](https://github.com/py-pdf/pypdf/pull/4611)，评审快照 [`471417be`](https://github.com/py-pdf/pypdf/commit/471417be84b493c23455fba2c6c49a1b0e29169f)（父提交 [`a38eacde`](https://github.com/py-pdf/pypdf/commit/a38eacde0794157bc45c216e666177f1287cd047)），状态机修复 [`8d46681`](https://github.com/py-pdf/pypdf/commit/8d46681d60db2c8eecc31701c926f55057619fc4)，当前 head [`264adf30`](https://github.com/py-pdf/pypdf/commit/264adf303bd25ead539cf43a3739b21ecc4901e5)；PR open，尚无合并提交。
