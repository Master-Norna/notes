# 多开的半个单位：pypdf 的 Type3 取整窗口吞掉了一个真空格

`(A) Tj 1 0 Td (A) Tj`——两个 A，一个 Type3 字体。main 上 `extract_text()` 输出 `A A`，[#4664](https://github.com/py-pdf/pypdf/pull/4664) 的 head（`28ef7ad2`）上输出 `AA`。两个 A 之间那 0.5 em 的空，被当成了取整的误差吃掉。

PR 修的是 #4663：7.3.0 起，一份 Type3 字体的 PDF 在 `extract_text()` 里词内冒出空格，7.2.0 还是好的整句。修复在 `_handle_td`（`_text_extraction/_text_extractor.py:417-420`）加了四个条件，`Td` 的整数位移只要落进其中，就当作「字形 advance 被向上取整」，不插空格。四个条件里最宽的一条，放进了比它需要的大一倍的窗口。

## 四个条件放行的是什么

```python
if self.font.sub_type == "Type3" and ty == 0 and tx.is_integer() and 0 < str_widths < tx < str_widths + 1:
    # Type3 text can use rounded glyph positions with fractional advances.
    # This move is consistent with rounding up the width, so it is not a word gap.
    return tx
```

`tx`、`ty` 是 `Td` 的操作数，`str_widths` 是上一个 `Tj` 画完后文字笔前进的距离（`compute_str_widths` 把累计的 advance 除以 1000，变成文字空间单位）。`Td` 的返回值会变成下一次比较里的「已画宽度」：`Tj` 到来时 `crlf_space_check` 拿位移和 `(spacewidth + str_widths) * scale_prev_x` 比，够了才插一个空格。返回 `tx` 把 `str_widths` 换成了 `tx`，`(spacewidth + tx) * scale` 大于 `tx * scale`，空格就不插了。

整数 `tx` 满足 `str_widths < tx < str_widths + 1`，等价于 `tx = ⌈str_widths⌉`：位移恰好是 advance 向上取整的结果，多出来的那一点是取整的余数，不是词间距。代码注释里的 "rounding up the width" 说的就是这个。

PR 自己的新测试 `test_type3_rounded_td_preserves_word_spacing` 把三种位移放在同一行里：advance 1.25（`/Widths [500]`、`Tf 5`）之后依次 `Td 2`、`Td 3`、`Td 1`。2 比 advance 大 0.75，被当成取整抑制掉；3 是真的词距，插空格；1 比 advance 小，不触发这条也轮不到它插。head 期望 `AA AA`，base 上是 `A A AA`。窗口要是收到半个单位，这个 `Td 2` 也得跟着换成四舍五入的例子（比如 advance 1.6 配 `Td 2`，差 0.4）。

另外，`str_widths` 在算的时候已经乘过 `Tz`（水平缩放）而 `tx` 没有，所以窗口是一个绝对的 1 单位：`50 Tz` 下 advance 0.625、`Td 1` 照样被抑制。同一套取整机制在 `Tm` 逐字形绝对定位和 `TJ` 数组的数字偏移上没有对应处理；这两条在 102 份语料里没找到受害样本，留在了审查记录里，没写进评论。

## 附件里的误差最大正好 0.5

附件 `type3_repro.pdf`（#4663）有 1 页、两个 Type3 字体（`/FontMatrix [0.0005 0 0 0.0005 0 0]`），每个字形一个 `Tj`，后面跟一个整数 `Td`。7.2.0 的 plain 输出是整句 `The most capable AI models could raise serious risks to global security and safety`；7.3.0 和 base 是 `The  most c apa b le AI mod e ls c ould  rais e  seri ous  risk s  to g l oba l  sec u rity  and  s afe ty`。

这是 #4495 的连带：7.3.0 起 Type3 的 `/Widths` 按 `FontMatrix[0] * 1000` 缩放、保留小数，advance 从整数变成 0.585、1.5、1.833 这样的值。生产者写整数 `Td`，`tx - advance` 最大能到 0.5，比这个字体的词间距阈值（`spacewidth`，0.475 × 空格宽度 × 字号 / 1000，这里两个字体是 0.556 与 0.278 单位）大，base 就在词里插空格。

在 head 上统计被这四个条件命中的 `Td`：82 次里 76 次命中，`tx - str_widths` 的分布是这样的：

| tx − str_widths | 次数 |
| --- | --- |
| 0.001 | 4 |
| 0.166 | 6 |
| 0.167 | 1 |
| 0.332 | 31 |
| 0.334 | 9 |
| 0.415 | 10 |
| 0.500 | 15 |

最大值恰是 0.5——四舍五入到整数的误差上界。半个单位就装得下全部 76 次。

![type3_repro.pdf 里 76 次命中的 tx − str_widths：柱高是次数，绿色区（0–0.5）装着全部 76 次，红色区（0.5–1）是 #4664 的窗口多收的半个单位；0.5 处是合成例的 0.5 em 空隙](assets/fig1_window.png)

## 窗口里能塞进什么

条件是 `< str_widths + 1`，比 0.5 大了一倍：任何 `tx - advance` 小于 1 的整数位移都算取整。base 会插空格的门槛是 `tx - advance >= spacewidth`，所以真正被这条改写输出的，是 `spacewidth <= tx - advance < 1` 这一段——只要 `spacewidth` 小于 1 个单位（字号小，或者空格窄；`Tf 12`、空格 250 的字体算出来是 1.425），窗口里就含着一段比真实取整误差宽得多、base 本来会当成词距的空隙。

拿一个两字形的 Type3 合成 PDF 扫一遍 advance（`/FontMatrix [0.001 0 0 0.001 0 0]`、`1 Tf`、`12 0 0 12 72 700 Tm`、`(A) Tj 1 0 Td (A) Tj`，`/Widths` 从 100 改到 1000）：

| advance | base | head | tx − advance |
| --- | --- | --- | --- |
| 0.1 | `A A` | `AA` | 0.9 |
| 0.4 | `A A` | `AA` | 0.6 |
| 0.5 | `A A` | `AA` | 0.5 |
| 0.8 | `A A` | `AA` | 0.2 |
| 0.9 | `AA` | `AA` | 0.1 |

`/Widths [500]` 那行就是 0.5 单位的空隙：advance 0.5、`Td 1`，两个字形相隔 1 个单位（12 pt），中间空出来的 0.5 是 0.5 em，一个正常的词间空格。base 与 7.2.0 都给出 `A A`，head 给出 `AA`。0.9 那行两边一样，是因为 0.1 已经低于 `spacewidth`，base 本来就不插空格。

## 收紧到半个单位

把上界从 `< str_widths + 1` 改成 `<= str_widths + 0.5`，附件那份 PDF 的 plain 输出仍是正确的整句；同一张扫描表里，advance 0.1–0.45 的行回到 base 的 `A A`，0.5 及以上的行仍是 `AA`。

0.5 那条线上下各站着一种东西：附件里有 15 次 `tx - str_widths` 正好等于 0.5（advance 1.5、`Td 2`），它必须是取整；而上面的合成例，0.5 em 的真间隙也正好卡在 0.5。严格小于 0.5 会把附件里那 15 次挡在门外——实测输出回到 `The most c apable AI models c ould rais e serious  risk s  to global sec urity  and s afety`；闭区间则放进了这道合成例。所以评论里只说到「收紧到 `<= str_widths + 0.5` 仍能修好附件」——剩下的边界取哪边，是作者的取舍。

> Also, `tx < str_widths + 1` accepts a move up to one full text-space unit above the advance, which can swallow a real gap for small advances: … In the attached PDF, `tx - str_widths` reaches at most `0.5` (exact half-unit), so tightening the bound to `<= str_widths + 0.5` would still fix it.

## 102 份 Type3 语料里没有碰到

PDFBox 语料里筛出 102 份至少一页含 `/Subtype /Type3` 的 PDF，base 与 head 各跑一遍：plain 输出变了 3 份，layout 一份没变（补丁没碰 layout）。三份里 `PDFBOX-2137-0.pdf` 删掉的是取整误差插进去的空格（`Cl ass` → `Class`、`C:\Output \TestDoc.PDF` → `C:\Output\TestDoc.PDF`）；另外两份是解释不了的 Type3 字体（没有 ToUnicode、字形名是 `/Gxx`，读出来都是占位码），两边都不可读。没有一份是把真词粘在一起的反例。

也就是说，被窗口吞掉的 0.5 em 间隙只在合成里出现；102 份真实文件里没有这种输入。

## 怎么复现

两棵树各跑同一个脚本，`PYTHONPATH` 指向树根，先核脚本打出的 `PYPDF_FILE`（本机 `python` 默认 import site-packages 里的发行版，不指路两棵树会跑成同一份代码）。脚本用 `PdfWriter` 造一页两字形的 Type3 PDF（字体字典里给 `/FontMatrix`、`/Widths`、`/CharProcs` 与 `/Encoding`），只改 `/Widths` 就得到扫表的每一行。附件从 #4663 下载，plain 与 layout 各抽一次；7.2.0、7.3.0 各留一份 `pypdf/`、同样用 `PYTHONPATH` 指过去，对照这两版的两句输出。102 份语料是 PDFBox 里按 `/Subtype /Type3` 筛出来的文件，每份最多前 40 页，base/head 各跑一遍两种模式比输出。

## 窗口的宽度从哪来

这次修复的方向对着：7.3.0 之后 Type3 的 advance 带小数，整数 `Td` 的余数会被当成词距。`0 < str_widths` 排掉没有 advance 的位移，`ty == 0` 排掉换行，`tx.is_integer()` 排掉带小数的 `Td`，只留「整数位移比 advance 大一点」这一种。问题只在把「一点」定成了 1 个单位：附件里 76 次命中的误差上界是 0.5，代码却按向上取整（可以到 1 以下任意大）开了窗口。

**窗口该多宽，从证据里最大的那个误差来，不从更宽的假设来。**

评论 12-18 发在 `_text_extractor.py:417` 的行内，同一段又指出 layout 模式对这份附件仍是 7.3.0 的乱码（那是 `_fixed_width_page.py` 自己的取整逻辑，补丁没碰）。到 12-20，PR 仍 OPEN，head 没动，没有回音。
