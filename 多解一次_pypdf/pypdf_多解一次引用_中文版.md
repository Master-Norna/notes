# 多解了一次引用：pypdf 的 form 检查崩在一条悬空引用上

`PDFBOX-1037-0.pdf` 第 6 页，main 上 `extract_text(extraction_mode="layout")` 返回一个空串；[#4662](https://github.com/py-pdf/pypdf/pull/4662) 的 head（`fc672153`）上，同一页抛 `AttributeError: 'NoneType' object has no attribute 'get_object'`。同一份文件，换回默认的 plain 模式就还是一个空串——异常被一根 `except Exception` 接住，只留下一条警告。

这个 PR 在给 layout 模式补 form XObject 的文本抽取。它的上一版把遍历写了两份，12-17 Stefan 的 review 要求共用实现、参数化既有测试；作者重写后的 `fc672153` 里，新增的 `select_form_xobject()` 把「这个 `Do` 的操作数是不是一张可用的 form」拆成六道检查：操作数不是名字、资源里没有 `/XObject`、`/XObject` 不是字典、字典里没有这个条目、条目不是流、流是图片。检查不过就返回 `None`，调用方当作没有这张 form 处理。六道检查之外，有两道前面各多挂了一次 `.get_object()`。

## 六道检查里的两次 `.get_object()`

head 的 `pypdf/_text_extraction/_form_xobject.py:85-104`（节选）：

```python
    if not isinstance(operand, (str, bytes)):
        reason = "the operand is not a name"
    elif "/XObject" not in resources:
        reason = "no /XObject in the resources"
    else:
        xobjects = resources["/XObject"].get_object()
        if not isinstance(xobjects, DictionaryObject):
            reason = "/XObject is not a dictionary"
        elif operand not in xobjects:
            reason = "no such entry in /XObject"
        else:
            candidate = xobjects[operand].get_object()
            if not isinstance(candidate, StreamObject):
                reason = "the XObject is not a stream"
```

第 92 行、第 98 行各一次。`DictionaryObject` 的下标取值自己就会解引用（`generic/_data_structures.py:626`）：

```python
    def __getitem__(self, key: Any) -> PdfObject:
        return cast(PdfObject, dict.__getitem__(self, key).get_object())
```

`[]` 拿到的已经解过引用，再调 `.get_object()` 会怎样？`PdfObject.get_object()` 的默认实现是 `return self`（`generic/_base.py:199`）——正常对象上这一次调用什么也不做。只有 `IndirectObject` 才真去 reader 里取对象（`IndirectObject.get_object()` 调 `self.pdf.get_object(self)`，`_base.py:380`）；指向的对象在文件里不存在时，reader 打一行 `Object 21 0 not defined.`，返回 `None`（`_reader.py:744`，非 strict）。到 `None` 这里，再 `.get_object()` 就没有方法可调了。

## 这一页写了什么

`PDFBOX-1037-0.pdf` 是 PDFBox 语料里的一份真实文件，6,594 字节。第 6 页（从 0 起算的索引 5）的内容流只有一句 `q … /Z_Im0 Do Q`；页的 `/Resources` 里写着 `/XObject << /Z_Im0 21 0 R >>`，而对象 21 在文件里没有定义。

| 树 | layout | plain |
| --- | --- | --- |
| base `a15ef0df` | `''` | `''`（警告 `'NoneType' object is not subscriptable`） |
| head `fc672153` | `AttributeError`（`_form_xobject.py:98`） | `''`（警告 `'NoneType' object has no attribute 'get_object'`） |
| 删掉两处 `.get_object()` | `''` | `''`（警告 `the XObject is not a stream`） |

![同一个悬空的 /Z_Im0：base 不走 Do、得空串；head 的 [] 已由 __getitem__ 解出 None，又调一次 .get_object() 抛 AttributeError；删掉两处 .get_object() 后 None 交给 isinstance、落进 reason 分支](assets/fig1_two_derefs.png)

base 的 layout 返回空串，是因为它根本不走 form——那一页除了 `Do` 也没有别的文字。head 的 plain 还能返回空串，是因为 `_page.py:2140` 的 `except Exception` 把同一个 `AttributeError` 吞成了一条 `Impossible to decode XFormObject /Z_Im0: …` 警告；layout 没有这层网，异常一路冒到 `extract_text()`。

两个模式调的是同一个函数，`warn` 却只有 plain 打开：layout 的调用（`_fixed_width_page.py:153`）不传，函数的 docstring 说 layout 历来就忽略解析不了的 `Do` 操作数。悬空条目修好之后，layout 只是安静地返回空串；plain 会多出一条带理由的警告——`the XObject is not a stream`。

两处 `.get_object()` 各自都会炸：`/XObject` 本身悬空（`/Resources << /XObject 9 0 R >>`）时，第 92 行先抛；条目悬空时，第 98 行。拿一页合成 PDF 试：内容只有 `q /Z_Im0 Do Q`，对象 9 不定义，head 的 layout 在这两处各抛一次 `AttributeError`，base 两处都返回 `''`。

## 1,200 份里只崩了这一份

按体积从小到大扫 PDFBox 语料的前 1,200 份（都小于 8 MB），这是唯一一条新错误：layout 输出有 1,158 份与 base 相同，42 份有变化（都在补出 form 里的文字，没有一份丢掉 base 的 token），1 份新崩——就是 `PDFBOX-1037-0.pdf` 第 6 页。另一处错误（`PDFBOX-4623-0.pdf`）两棵树都抛 `LimitReachedError`，只有消息里的对象地址不同，不算差异。

1,200 份只此一例，但它是「base 返回空串、head 整页抛异常」的回归，而且落在 PR 自己的容错路径上。`select_form_xobject` 的 docstring 写着：

> Every other operand that names no usable XObject means the file references something it does not define, which `warn` reports.

`warn` 要报告的就是「引用了一个没定义的东西」。这一页上它没来得及报告，先在门口抛了异常。

## 把两次 `.get_object()` 删掉

`isinstance(None, DictionaryObject)` 是 False，`isinstance(None, StreamObject)` 也是 False。两处 `.get_object()` 删掉，现有的两道判型检查就接得住 `None`，理由落进已有的 `reason` 分支：

```python
        xobjects = resources["/XObject"]
        ...
            candidate = xobjects[operand]
```

上面表格第三行就是这个改法的结果：两组合成样例与真实样本的 layout 都回到 `''`，plain 的警告也从异常串换成了正常的理由。回归测试可以把一条悬空条目加进 `test_extract_text__form_xobject__ignores_non_form_operands` 的参数表，再补一条 `/XObject` 自己悬空的。

## 怎么复现

同一个脚本在两棵树上各跑一遍，`PYTHONPATH` 指向树根，先核脚本打出的 `PYPDF_FILE`——本机 `python` 默认会 import site-packages 里的 pypdf 发行版，不指路的话两棵树跑的是同一份代码。脚本只做两件事：拼一页最小的 PDF（内容流 `q /Z_Im0 Do Q`，`/XObject << /Z_Im0 9 0 R >>`，对象 9 不写），再对页面各调一次 `extract_text()` 与 `extract_text(extraction_mode="layout")`，把输出或异常、连同栈顶的文件名与行号打出来。真实样本把输入换成 `PDFBOX-1037-0.pdf` 的索引 5。语料那一节是同一套比法：1,200 份文件在两棵树上各跑一遍 layout，比输出的哈希。

## 同一条规则的另一面

审查系列前一篇《少了一次解引用》里，`.get()` 不解引用，间接 `/Size` 原样进了 `>` 比较，抛 `TypeError`。这里反着来：`[]` 已经解过一次，又调 `.get_object()` 解第二次——第一次给出 `None`，第二次只能报 `'NoneType' object` 没有 `get_object` 属性。

`PdfObject.get_object()` 默认 `return self`，所以多解一次在正常对象上永远看不出问题：测试里没有悬空引用，这行就只是白写。它只在第一次解出 `None` 的那一格上现形。看到 `d[k].get_object()` 的写法，问一句「这个 `d[k]` 可能是 None 吗」就够。

怎么扫：diff 里所有 `].get_object()` 与 `).get_object()` 的行，往回看被解的值是 `[]` 来的，还是 `.get()`、`raw_get()` 来的。前者已经解过，不该再解；后者才需要。

**`[]` 已经解过引用；再解一次，在正常对象上是空操作，在悬空引用上就是 `None.get_object()`。**

评论在 12-18 晚上发在 #4662 的会话里，三条发现写在一起——这条，加上 form 文字状态泄漏、纯矢量 form 每次 `Do` 全量解析。到 12-20，PR 仍停在 `fc672153`：作者两次请求复审，维护者 12-19 补了几条意见（函数名以动词开头、测试能不能复用常规模式的例子、近 500 行的改动更容易被拖），三条缺陷还没有回音。
