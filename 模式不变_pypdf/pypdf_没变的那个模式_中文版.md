# 作者说没变的那个模式变了：pypdf 合并两种模式的字体查找

[#4620](https://github.com/py-pdf/pypdf/pull/4620) 的正文里有一句 `plain text mode did not change`。我把它当断言跑了一遍：同一份 PDF，main 的 plain 模式出文本（乱码，但没抛），这个 PR 上抛 `AttributeError: 'NoneType' object has no attribute 'get_object'`。

## 改的是什么

pypdf 抽文本有两种模式。plain 按内容流的顺序拼字符串，layout 用坐标算间距和换行。两套代码各找各的字体：layout 的 `_layout_mode_fonts()` 自己从页面的 `/Resources` 出发，找不到 `/Font` 就沿 `/Parent` 往上；plain 的 `_get_fonts()` 另有一套遍历。同一页在两种模式下可能用不同的字体，间距与断行也就跟着不同。

分叉是历史造成的：layout 模式后加，字体查找沿用了自己的写法，没回头合并。

#4620 想消掉这个差异。它新写了一个 `_create_fonts()`（`pypdf/_page.py:142`），把「从 `/Font` 字典建 Font 对象」抽出来，两种模式共用。同一批字体、同一套解引用，输出才可能一致。

旧的 `_layout_mode_fonts()` 被整个删掉，全仓没有残留引用，`_fixed_width_page.py` 里三处 docstring 也跟着改了。这一步比新增函数更能说明意图：不是给 layout 打补丁，是把两套查找合成一套。

## 一行代码的位置

新函数里这一句在 `try` 外面（155 行）：

```python
font_dictionary = font_resources[font_name]
```

`DictionaryObject.__getitem__` 会顺手解引用。如果页面没有挂到 reader 上（`page.pdf is None`），而 `/Font` 里是一个悬空的 `IndirectObject`，解引用就落到 `None.get_object()`。

main 上同一句在 `try` 里（`_page.py:2020` 起），`except (AttributeError, TypeError)` 接住，plain 模式降级成 Unknown 字体继续出文本。PR 把解引用挪到 try 外，异常就直接冒出来——**plain 模式也冒**。

`try` 里包的是 `Font.from_font_resource(font_dictionary)`，建不出 Font 就 `continue`，这个条目被跳过。plain 模式读不到字体时用 Unknown 兜底，文本照出，编码不对，所以下面表里那行是乱码。

我用 `create_blank_page()` 造了一页，`/Font /F1` 写成 `IndirectObject(99, 0, None)`，几种模式各跑一遍：

| 模式 | main | #4620 |
| --- | --- | --- |
| plain | 出文本（乱码，不抛） | `AttributeError` |
| layout | 空字符串 | `AttributeError` |

## 合成可达与真实零命中

这个样本是造出来的：正常的 `PdfReader` 出来的页都挂着 reader。但 `create_blank_page()` 是公开 API，建完页、挂上去之前调 `extract_text()`，就落在这个形态里。

真实语料是另一个数。第一轮扫了 174 份、380 页：`resources/` 里 73 份、`pdf_cache` 里 iss2877 那组、JIRA 附件抽 100 份。iss2877 单独列出来，是因为 PR 声称变化只在它那 4 页——那是一份 `/FontDescriptor` 畸形的文件，正好用来对照两边的差异是不是同一处。第二轮扩到 311 份、每份前 50 页，共 1,289 页。两种模式跑 main 与 PR，差异都是 0 页。

扫法很直接：同一份文件，两棵树各跑 `extract_text()` 与 `extract_text(extraction_mode="layout")`，结果落 JSON，再逐份比。异常也记下来——这一轮所有异常两边相同，所以差异只可能来自文本。

PR 自己声称扫了 465 份，只有 iss2877 的 4 页变化，也在我这两轮的覆盖里。

所以这条不是「用户已经在踩」，是「PR 正文的概括对一个公开用法不成立」。

这两句要分开写。**合成可达加真实零命中，结论是「值得提，但不阻塞」**；写成「有缺陷」会夸大，写成「没影响」会把那句错话放过去。

## 另一个没写进正文的变化

`/Resources` 为 null 或空字典时，layout 模式不再往父页找字体。`_get_page_resources()` 对 `is_null_or_none` 提前返回空字典，继承就被截断了；main 的 layout 自己走 `/Parent`，能拿到父页的字体。

| 页面的 `/Resources` | main layout | #4620 layout | plain（两棵树） |
| --- | --- | --- | --- |
| `null`，父页有 `/F1` | `iiii ... end` | `""` | `""` |
| `{}`，父页有 `/F1` | `iiii ... end` | `""` | `""` |

按 32000-2 的 7.7.3.4，「沿 `/Parent` 找到的第一个 `/Resources` 整体使用」，`{}` 这一格 PR 是对的：页面自己声明了资源字典，就是空的，不继承。`null` 那一格按 7.3.9「null 等同省略」应该继续继承，但 plain 两棵树本来就不继承——这是既有行为，不能算到这个 PR 头上。

「整体使用」四个字是关键。资源字典沿页树继承，找到的第一个整份生效，父页的 `/Font` 不会逐键并进来。

PR 正文只提了 null 时警告文案的变化，没提继承。这条不阻塞，值得补一句。

顺带看到一个改进，也没有测试：页面未挂 reader、但字体是直接字典时，main 的 layout 出空字符串，PR 能出 `hello`，与 plain 一致。方向对，没覆盖。

PR 的测试也跑了一遍：`pytest tests/test_text_extraction.py -m "not samples and not enable_socket"` 是 130 passed、33 deselected，新加的 socket 测试单跑 2 passed。这些测试覆盖的是「两模式输出一致」的正向场景，没有覆盖未挂 reader 的页。

## 否定句要当断言验

「plain 模式没有变」这种句子在 PR 描述里很常见，读起来像背景说明，实际是一个可以跑的断言。改动把两条路径合成一条时，最该验的就是「另一边」——新代码就是为两边共用写的。

这份 PR 的正文里能挑出三类句子：「plain 模式没有变」「两模式现在读同一批字体」「null 的警告改了」。第二句与新代码直接对应，跑一遍就能确认；第三句是文案，看一眼就够；只有第一句看起来像背景，实际是一个跨模式的断言。

我把它写成一行清单：句子、对应的代码路径、能跑的最小样本、结果。四个格子填完，否定句要么变成事实，要么变成一条评论。不填的，就只是作者的概括。

做法不聪明：同一份样本，两种模式，两棵树，几个格子。贵的是想起来去跑。

「真实语料零差异」能证明这次合并没有伤到现有文件，不能证明每个公开入口都没变。这两句话的范围不一样，前者靠扫语料，后者只能靠构造样本。

合并方向是对的，真实语料也没有差异。错的只是那一句概括。
