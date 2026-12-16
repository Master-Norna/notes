# 少了一次解引用：pypdf 容忍 PR 里的一个 TypeError

一页的 PDF，trailer 里写着 `/Size 4 0 R`。`PdfWriter(clone_from=reader)` 抛 `TypeError: '>' not supported between instances of 'int' and 'IndirectObject'`。

[#4651](https://github.com/py-pdf/pypdf/pull/4651) 要容忍的是另一种 trailer：没有 `/Size`。main 上 `clone_reader_document_root()` 用 `reader.trailer["/Size"]` 读，缺键就抛 bare `KeyError`（[#4650](https://github.com/py-pdf/pypdf/issues/4650)），`PdfReader` 刚把页交出来，`PdfWriter` 死在克隆路上。修复把那行换成 `.get()`，缺键确实不再抛了；同一行替换还顺手丢掉另一样东西：解引用。

## 一行替换，两件事

base（`2a69aa1e`）的 `_writer.py:1413`：

```python
trailer_size = cast(int, reader.trailer["/Size"])
if len(self._objects) > trailer_size:
```

PR 的旧 head（`ba43afa9`）同一行：

```python
trailer_size = cast(int, reader.trailer.get("/Size", 0))
```

`len(self._objects) > trailer_size` 是道防护：trailer 里的对象数是文件自己写的，克隆出来的对象数超过它，说明 trailer 在说谎——非 strict 模式记一条警告，strict 模式抛 `PdfReadError`。这道比较要成立，`trailer_size` 得是个整数。

`DictionaryObject` 没有覆写 `.get()`，拿到的是 `dict.get`：键在就原样返回值，值是间接引用时，返回的就是 `IndirectObject` 本身。想读原始值，库里有明说的 `raw_get()`（`_data_structures.py:571`）；`.get()` 同样不解引用，只是不带着这层意思，替换发生得很安静。`__getitem__` 则明确要解（`generic/_data_structures.py:626`）：

```python
def __getitem__(self, key: Any) -> PdfObject:
    return cast(PdfObject, dict.__getitem__(self, key).get_object())
```

PDF 的值经常是间接引用。`[]` 读的时候顺手解掉，`.get()` 不解。这一行替换于是装了两件事：缺键容忍是 PR 的本意，解引用丢失是附带的。`cast(int, ...)` 只给类型检查看，运行时原样放行。

消费方拿到没解开的值，下场分两种：比较、算数抛 `TypeError`；`==`、`!=` 不抛，恒真或恒假，分支悄悄走错。这个 case 是前一种。

![同一个 /Size 4 0 R：base 的下标取值顺着箭头拿到本体 3，旧 head 的 .get() 把引用本身原样交给防护比较、当场崩，新 head 先解引用再判型、非整数归 0；三行对应下表的三列](assets/fig1_dereference_paths.png)

## 三棵树，十一种形状

把 `/Size` 写成十一种形状，base、PR 旧 head、PR 新 head 三棵树各跑一遍 `PdfWriter(clone_from=reader)`：

| `/Size` 形状 | base | 旧 head | 新 head |
| --- | --- | --- | --- |
| 缺失 | `KeyError` | OK | OK |
| 直接 `6` | OK | OK | OK |
| 直接 `6.0` | OK | OK | OK |
| 直接 `/Bad` | TypeError·NameObject | TypeError·NameObject | OK |
| 直接 `(6)` | TypeError·TextStringObject | TypeError·TextStringObject | OK |
| 直接 `null` | TypeError·NullObject | TypeError·NullObject | OK |
| 直接 `true` | TypeError·BooleanObject | TypeError·BooleanObject | OK |
| 间接 → `6` | OK | TypeError·IndirectObject | OK |
| 间接 → `6.0` | OK | TypeError·IndirectObject | OK |
| 间接 → `/Bad` | TypeError·NameObject | TypeError·IndirectObject | OK |
| 间接 → 悬空 | TypeError·NoneType | TypeError·IndirectObject | OK |

TypeError 的完整消息形如 `'>' not supported between instances of 'int' and 'IndirectObject'`，第二个类型就是没被解开的值的类型，消息里点了名。

三组行各说一件事。「缺失」行是 PR 的本意：base 抛 `KeyError`，`.get()` 之后走防护检查。「间接 → `6`」「间接 → `6.0`」两行是回归：base 用 `[]` 解出数字，克隆、写回都成功；旧 head 拿着 `IndirectObject` 本体去比大小。base 能处理的输入，PR 处理不了，回归在这里。剩下六行 base 也抛，新 head 一并过了：解出来不是整数就按 0 处理。

按 0 处理不是新发明。reader 读同一个 `/Size` 也用 `.get("/Size", 0)`，后面紧跟 `isinstance` 判断（`_reader.py:268-273`），非整数一律当 0。修法是把 reader 自己的惯例搬给 writer。

语料也扫了：3,796 份文件里 `/Size N N R` 命中 4 处，只有 1 处在 trailer（`PDFBOX-4030-0.pdf`），指向不存在的对象，两棵树都崩。「间接且能解析出数字」的真实样本是 0。32000-1 表 15 本来就要求 `/Size` 不得是间接引用，但畸形输入正是这个 PR 想容忍的那一类，回归发生在它自己的地盘上。

复现不用找真实文件：一页的 PDF，trailer 写成 `<< /Root 1 0 R /Size 4 0 R >>`，对象 4 的体是 `3`——PR 新测试里的 `_pdf_with_indirect_trailer_size` 拼的就是它，旧 head 上克隆抛开头那条 TypeError，base 正常出一页。比树时记得让 `sys.path` 指到工作树、打印 `pypdf.__file__` 核一遍，默认 `python` 会 import site-packages 里的发行版，两棵树跑成同一份代码。

## 评论里写了什么

12:53，行内评论发在 `_writer.py:1413`，三段：指认机制，`.get()` 不解引用，间接 `/Size` 在 base 上能克隆、在 head 上抛 `TypeError`；说明只加 `.get_object()` 不够，解出来的还可能是 name、string、float 或 `None`（悬空引用），`/Size /Bad` 解引用之后照样崩在比较上；最后给修法，照 reader 的惯例，先解引用、再判型：

```python
trailer_size = reader.trailer.get("/Size", 0)
if isinstance(trailer_size, IndirectObject):
    trailer_size = trailer_size.get_object()
if not isinstance(trailer_size, int):
    trailer_size = 0
```

## 一个多小时之后

14:40，修复提交进了分支，形状与评论里的片段相同，理由也写进了代码注释：`/Size` 可能是间接引用，解出来仍可能是 name、string、float 或 `None`，reader 把非整数一律当 0，这里照做。14:42，作者留言：`You are right on both counts, and that is my regression.` 两条都对，而且是他引入的回归。

作者还主动说了一句：`I have not added a regression test for the indirect case yet, and I would rather say that than imply coverage I did not write.` 14:51，测试补上：`tests/test_writer.py` 两个用例，间接 `/Size` 解析成数字的、解析成空的，各克隆写回读一遍。第二条留言：`Added the regression test, so the promise in my last comment is kept.`

对着上面的表看这两个用例：第一个在旧 head 上红、base 上绿，是回归测试；第二个（悬空引用）base 和旧 head 都红，`[]` 解出 `None` 照样崩在比较上，新 head 才变绿。十一种形状在新 head（`b8ecd2b3`）上复跑，全部 OK：作者的用例盖住表里两行，其余九种也过了——缺失和直接整数走原有路径，剩下七种经解引用与判型兜底归了 0。

## 同一个机制的另一种形态

[#4647](https://github.com/py-pdf/pypdf/pull/4647)（append 容忍缺对象的注解）里，同一个机制换了形态。head 的 `_writer.py` 先解了 `/A`：

```python
action = ano.get("/A")
if isinstance(action, IndirectObject):
    action = action.get_object()
```

紧接着的判断里用 `action.get("/S") != "/GoTo"` 判 GoTo。`/A` 解了引用，说明作者知道这个模式；`/S` 没有。`/S 6 0 R` 指向 `/GoTo` 时，`IndirectObject != "/GoTo"` 恒真，GoTo 分支静默跳过，注解原样克隆，没有异常。这是 `!=` 形态的下场。

不过这条没发。错页后果要 `/D` 用整数页索引（`/D [1 /Fit]`）才现形，而 32000-1 规定本地 GoTo 的目的地首元素须是页面对象的间接引用，整数页号只用于远程跳转。按合规的 `/D [7 0 R /Fit]` 重验，base 与 head 写回再读都指向同一页。畸形组合才回归，语料 0 样本，留档，评论不发。

库里还有一处旧的同款：`_reader.py:1880` 的 `add_form_topname` 也用 `.get("/Size", 0)` 接算式，比这个 PR 早。

## 怎么扫

扫 diff 的时候，每一处新增的 `.get(` 都值得对照一眼被删掉的旧行：如果是 `d["…"]` 换过来的，顺着这个值往下游走一遍——比大小、做算数，还是只判等。样本也好造：把值写成 `N 0 R`，指向整数、名字、字符串、浮点各来一份，再加一份悬空的，三棵树各跑公开入口，哪一格变色一眼就看见。

把 `[]` 换成 `.get()`，缺键确实不再抛了；同一行还丢掉一次解引用，间接 `/Size` 从能克隆变成抛 `TypeError`。**一行替换可以同时是一次修复和一次回归，测试只看着前一件。**

评论发出去一个多小时，修复与测试就落了地。#4651 等维护者评审，#4647 留档。