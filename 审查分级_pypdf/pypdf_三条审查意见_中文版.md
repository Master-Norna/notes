# pypdf 上的三条审查意见：一条留下，一条降级，一条撤回

12 月 8 日，pypdf 有一个从内嵌 TrueType 字体反推编码的 PR（[#4609](https://github.com/py-pdf/pypdf/pull/4609)，修 #4591）。我读完补丁，给了三条「合入前要修」。到第二天，三条里只有一条原样留下：一条降成可选项，一条被我主动撤回。

| 意见 | 复现 | 结局 |
| --- | --- | --- |
| `/FontFile3 /Subtype /OpenType` 走直接下标，`KeyError` | 合规输入、入口可达，真实样本为零 | 留下，接受兜底取键 |
| 没有 `/ToUnicode` 时第二次 `get_encoding()` 覆盖内嵌编码 | 只在四项不全的混合样本上成立 | 撤回「覆盖」，只留重复计算 |
| strict 下字体流错误先冒泡 | 两边都抛 `PdfReadError`，只是先后不同 | 降为测试覆盖问题，guard 放回 |

撤回不是发现自己报错了那么简单。三条意见里，撤回的那条当场就能复现；问题出在复现用的样本。

## 留下的：`/FontFile3 /Subtype /OpenType` 让 `extract_text()` 崩

补丁把「从内嵌字体取编码」接到 `_cmap.py` 的新函数上。取解析器时它这样写：

```python
font_file_handlers[font_sub_type]
```

表里只有三个键：`Type1`、`TrueType`、`/Type1C`——前两个不带斜杠，第三个带，光看键名就有点可疑。而 PDF 1.7 的 Table 126 允许 `/FontFile3` 用 `/Subtype /OpenType`，列了三类：TrueType（或 CIDFontType2）字典里带 `glyf` 的程序、CIDFontType0 字典里带 CIDFont 运算符的 `CFF `、Type1（或 CIDFontType0）字典里不带 CIDFont 运算符的 `CFF `。Arlington 的机读模型更细，按字体字典分表：TrueType 字典的 `FontFile3` 只允许 `[FontFile3OpenType]`，也就是说 `/OpenType` 是这一格唯一合法的标注。

一份 Noto Sans 子集，把字体流换成 `/FontFile3 /Subtype /OpenType`：main 上能抽出文本（虽然抽错），这个 PR 的树上直接 `KeyError: '/OpenType'`。

成立还要过第二道：这条路径有没有真实文件能走到。入口在 `_cmap.py:98`，条件是「Type1 且没有 `/Encoding`」或者「symbolic TrueType」，非 symbolic 的 TrueType 和 MMType1 根本不进这个函数。所以先把样本对到入口上，再谈结论。

第三道是真实样本。`resources/` 和 `tests/pdf_cache` 里 `/OpenType` 零命中；`pdf-issues#713` 那份 `type.pdf` 确实是 `/FontFile3 /Subtype /OpenType`，但它挂在 Type0→CIDFontType0 的复合字体下，压根不进这张表，两棵树都能抽出 `'abc '`。也就是说，这条能复现、入口可达、输入合规，但现实里还没有一份这样写的简单字体。评论里我按这个分寸写：`== "Type1C"` 加忽略也能修掉 `KeyError`，不要求这个 PR 支持 `/OpenType`。作者 12 月 9 日回了两条：Table 126 确实包括 TrueType 字典，`/OpenType` 可以路由到新函数；strict 那条则是 `I'm putting it back.`。这条意见留下。

## 撤回的：没有 `/ToUnicode` 时编码被覆盖

补丁里有一句：

```python
if not (encoding and character_map):
    encoding = self.get_encoding(...)
```

没有 `/ToUnicode` 时 `character_map` 恒空，条件恒真，`get_encoding()` 就跑第二遍；第二遍走 core 字体分支，标准编码一盖，第一遍从内嵌字体推出来的编码就没了。

我构造的样本是 core 字体名 `/Helvetica` 加内嵌 Type1（`dup 65 /alpha put`）。三棵树的结果：main `α`，PR 树 `A`，未改动的基线 `A`。看起来是一条干净的功能回归，「嵌入的字体被标准字体覆盖」这个说法也就写进了审查正文。

错在样本。标准 14 字体能不能内嵌？32000-2 的勘误（Table 109）是允许的——「specifying them enables a standard font to be overridden」，9.8.1 的 NOTE 还说 descriptor 里的字段就是指向被嵌入的那份程序。但同一行还有半句：FirstChar、LastChar、Widths、FontDescriptor 四项必须同存或同缺。我的样本有 `/FontDescriptor`（含 `/FontFile`），没有 `/Widths`，是混合态，落在规范之外。

把四项补齐再跑：main、PR、基线三棵树都是 `α`，行为不变。覆盖只在非合规输入上发生，「功能回归」不成立。

于是我发了一条更正，把「覆盖」撤回，只留下另一半：没有 `/ToUnicode` 时 `get_encoding()` 确实跑两次，每次都对字体数据做一遍完整 sha256；10 MB 的程序，一次 7.95 ms、一次 0.03 ms。改成 `if not encoding` 就只跑一次。这个改动我验过：291 个真实字体、五个字段三向对照全无差异，全量 2606 passed，421 次调用里没有一次返回空值。作者后来认可 `if not encoding` 更干净，但这是可选优化，不是合入条件。

## 降级的：strict 下谁先抛

第三条更微妙。补丁把 `generic/_font.py:419` 的 `try/except PdfReadError` 换成了裸 `isinstance`。我把样本的 `/FontFile2 7 0 R` 改成不存在的 `8 0 R`：main 在 `strict=True` 下仍能出文本（警告后跳过），PR 树抛 `PdfReadError: Could not find object.`。

一开始我写的也是「strict 回归」。再查才发现两边期望的都是 `PdfReadError`，差别只在谁先抛：main 把 `0xfcc4` 的字体错误记进日志，最后传到测试的是内容流被包出来的 `Error reading PDF file.`；PR 树字体错误先冒泡。同一份文件，把 guard 对调就能互换消息。

所以这不是行为回归，是 #2995 那条测试的 strict 分支不再走到内容流。strict 该不该在字体流坏掉时抛，属于项目的契约取舍，交维护者定。作者 12 月 9 日回了一句 `I'm putting it back.`，guard 放回去了。

同日我还撤了一条小意见的级：`if not font_descriptor.font_file` 看起来会把只有 `/Length`、没有 `/Length1` 或 `/Filter` 的字体流当成假值（pypdf 读入的流不保留 `/Length`，`bool(stream)` 是字典长度）。但 Table 127 对 Type1/TrueType 要求 `/Length1`、对 `/FontFile3` 要求 `/Subtype`，合规流永远为真；`resources/` 里 63 份可读 PDF、243 个字体流没有一例缺失。这条只能由不合规文件触发，降成 nit。

## 隔天的另一份补丁：只发两条

12 月 9 日中午，另一份补丁进了视野：[#4615](https://github.com/py-pdf/pypdf/pull/4615)，把 trailer 的 `/Prev`、`/XRefStm` 不是整数时按缺失处理。方向对：PDF 1.7 的 Table 3.13 和 32000-2 的 Table 15 都要求 `/Prev` 是直接整数，用 `raw_get()` 而不是 `[]` 去读，正好绕开「xref 还没读完就解引用」的循环。

但同一处机制漏了一格：xref 流字典里的 `/XRefStm` 仍走 `xrefstream["/XRefStm"]`，会解引用。`/XRefStm 4 0 R` 在这个 PR 上照样 `AttributeError: 'PdfReader' object has no attribute 'stream'`。这条值得提，因为 pypdf 是有意保留这条路径的——#4451 为一份 Word 2010 生成、后来被别的工具写进 `/XRefStm` 的真实 hybrid 文件加过测试，那份文件就在 Common Crawl 的 `3472.zip` 里。评论里需要说清的分寸是：那份真实文件里的 `/XRefStm` 是直接整数，间接引用形式没有现实样本，所以论据是「同一处代码、同一个异常、同一类输入」，不是「已有用户报告」。

还有一处规范上的坑。`/Prev` 必须是直接整数，这是 1.7 和 32000-2 的说法；手上那份 ISO 32000-1:2008 的 Table 15 却印着「shall be an indirect reference」，正好相反。推断是漏印了 `not`，但查不到公开勘误：PDF Association 的勘误站明文说不收 32000-1 与已撤回的 ISO 出版物，`pdf-issues` 仓库搜 `Prev trailer` 也没有条目。所以对外只说「以 1.7 / 32000-2 为准」，不说「标准印错了」。

最后发出去的是 224 字符的总评加两条行内：一条讲漏掉的 `/XRefStm`（857 字符，顺带提醒 #4587 正在把同一段抽成 `_try_read_xref_stm()`，合并顺序要协调），一条讲警告消息里 `IndirectObject.__repr__` 带了 `id(self.pdf)`、每次运行都变、测试只能做子串断言（314 字符）。`/Prev -5` 仍报 `ValueError: negative seek value`、`2**63` 仍 `OverflowError`，只在第一条末尾用一句备注带过；docstring 的双反引号、`TrailerKeys` 字面量、测试位置都不提。

评论发出几小时后，#4587 先合了，#4615 变成冲突，维护者在 10:59 留了 `Please review the merge conflicts`。顺序提醒没有白写。

三条意见都发在 #4609 上，第二天只剩一条。留下的那条也不是最严重的——它只是唯一一条能同时说清「输入合规、入口可达、修法明确」的。
