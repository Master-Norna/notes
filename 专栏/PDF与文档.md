<div align="center">

# PDF 与文档

pypdf 与 epub-start：对象语、页面框、图像与 EPUB 里的中文路径，以及在别人的 PR 上读出来的十四条审查判据。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
<tr>
<td width="88" align="center" valign="top"><a href="../旧期望_pypdf/pypdf_旧期望_中文版.md"><img src="../旧期望_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 的字面串转义：按规范改对之后，红的是旧期望](../旧期望_pypdf/pypdf_旧期望_中文版.md)**

ISO 32000-1 7.3.4.2 的两条转义规则：`\633` 高位溢出取 `& 0xFF`、未知转义丢反斜杠；tika-935996.pdf 的 `/Creator` 从 `C:\DEB\6338` 变 `C:DEBł8`，三个 CI job 红在旧期望上；#4772 仍 OPEN。

<sub>2027-01-02 · [English](../旧期望_pypdf/pypdf_Stale_Expectation_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../XMP属性_pypdf/pypdf_XMP属性_中文版.md"><img src="../XMP属性_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 的 XMP setter：属性写在第三份 rdf:Description 上，它只清第一份](../XMP属性_pypdf/pypdf_XMP属性_中文版.md)**

bag、seq、lang-alt 三组读取器补上属性形态（#4768 的 AttributeError）；Distiller 5 的 XMP 有三份 `rdf:Description`，setter 只清第一份、14 份真实文件旧值残留，`_remove_property()` 清掉所有 `about` 相同的份；#4769 仍 OPEN。

<sub>2027-01-02 · [English](../XMP属性_pypdf/pypdf_XMP_Attribute_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../共享XObject_pypdf/pypdf_共享XObject_中文版.md"><img src="../共享XObject_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[共用一份 /Resources 的 Form XObject：pypdf 的 page.images 列了 201 条路径](../共享XObject_pypdf/pypdf_共享XObject_中文版.md)**

200 个 Form 共用 `/Resources`：base 列出 201 条前缀路径（0.47 秒）、1,200 层深链 RecursionError；head 改迭代 DFS、按对象身份去重，3,703 份语料 7 份真实差异；#4763 仍 OPEN。

<sub>2027-01-02 · [English](../共享XObject_pypdf/pypdf_Shared_XObject_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../重复目标_pypdf/pypdf_书签指向第一份_中文版.md"><img src="../重复目标_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[合并 PDF 后，第二份书签为什么指向第一份](../重复目标_pypdf/pypdf_书签指向第一份_中文版.md)**

catalog `/Dests` 与 `/Names/Dests` 两套索引；普通 append 在 head 修好，`clone_from` 保留旧字典时第二份仍指向第 0 页，#4733 仍 OPEN。

<sub>2027-01-02 · [English](../重复目标_pypdf/pypdf_Duplicate_Destinations_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../长度类型_pypdf/pypdf_长度非整数_中文版.md"><img src="../长度类型_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 的 `/Length` 不是整数：比较与 `read()` 各报一次 TypeError](../长度类型_pypdf/pypdf_长度非整数_中文版.md)**

非整数 `/Length` 在 base 的比较行与 `read()` 行各抛一次 `TypeError`；`not isinstance(length, int)` 回退到 `endstream`，strict 抛 `PdfStreamError("Stream length is not an integer")`，12-31 合并 `4fcd75e0`。

<sub>2026-12-31 · [English](../长度类型_pypdf/pypdf_Non_Integer_Length_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../嵌入CMap_pypdf/pypdf_嵌入CMap解析_中文版.md"><img src="../嵌入CMap_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 嵌入 CMap：codespace 有值，mappings 却是空的](../嵌入CMap_pypdf/pypdf_嵌入CMap解析_中文版.md)**

cidrange/cidchar 不在这一步（语法范围），缺 `endcodespacerange` 吞掉 bfchar 段是状态机缺陷（`8d46681` 修）；`_parse_encoding` 未接线，#4379 仍 OPEN。

<sub>2026-12-31 · [English](../嵌入CMap_pypdf/pypdf_Embedded_CMap_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../多解一次_pypdf/pypdf_多解一次引用_中文版.md"><img src="../多解一次_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[多解了一次引用：pypdf 的 form 检查崩在一条悬空引用上](../多解一次_pypdf/pypdf_多解一次引用_中文版.md)**

`[]` 已解过引用，又调一次 `.get_object()`：`PDFBOX-1037-0.pdf` 第 6 页 head 的 layout 整页抛 `AttributeError`，删掉两处即修。

<sub>2026-12-20 · [English](../多解一次_pypdf/pypdf_Extra_Dereference_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../Type3窗口_pypdf/pypdf_Type3取整窗口_中文版.md"><img src="../Type3窗口_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[多开的半个单位：pypdf 的 Type3 取整窗口吞掉了一个真空格](../Type3窗口_pypdf/pypdf_Type3取整窗口_中文版.md)**

附件里 76 次命中误差最大恰是 0.5，`< str_widths + 1` 宽了一倍：两字形合成 `A A` 变 `AA`，收紧到 `<= +0.5` 仍修得好附件。

<sub>2026-12-20 · [English](../Type3窗口_pypdf/pypdf_Type3_Rounding_Window_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../丢解引用_pypdf/pypdf_丢解引用_中文版.md"><img src="../丢解引用_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[少了一次解引用：pypdf 容忍 PR 里的一个 TypeError](../丢解引用_pypdf/pypdf_丢解引用_中文版.md)**

把 `[]` 换成 `.get()` 治了缺键的 `KeyError`，同一行也丢掉一次解引用：间接 `/Size` 从能克隆变成抛 `TypeError`；作者当天认领「that is my regression」，修复与回归测试跟着落地。

<sub>2026-12-16 · [English](../丢解引用_pypdf/pypdf_Missing_Dereference_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../错图_pypdf/pypdf_报错变成错图_中文版.md"><img src="../错图_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[报错变成了错图：pypdf 只展开了数据，没展开图片路径](../错图_pypdf/pypdf_报错变成错图_中文版.md)**

`/DCT` 在 main 上抛 `DeprecationError`，#4622 让它能读，图片却成了 218 B 的 PNG、第一个像素 (255, 216, 255)；全名 `/DCTDecode` 得到 632 B 与 (10, 20, 30)。

<sub>2026-12-11 · [English](../错图_pypdf/pypdf_Filter_Abbreviation_Image_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../模式不变_pypdf/pypdf_没变的那个模式_中文版.md"><img src="../模式不变_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[作者说没变的那个模式变了：pypdf 合并两种模式的字体查找](../模式不变_pypdf/pypdf_没变的那个模式_中文版.md)**

PR 正文写着 `plain text mode did not change`；未挂 reader 的页在 plain 下新抛 `AttributeError`，1,289 页真实语料却零差异，两句得分开写。

<sub>2026-12-11 · [English](../模式不变_pypdf/pypdf_Plain_Text_Mode_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../差异口径_pypdf/pypdf_62份文件还是110页_中文版.md"><img src="../差异口径_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[62 份文件还是 110 页：同一个补丁的两个差异数](../差异口径_pypdf/pypdf_62份文件还是110页_中文版.md)**

3 页口径数出 62 份文件的文本变了，全页口径数出 110 页、落在 74 份里；`chars_changed: 0`，变的只有换行与空格。

<sub>2026-12-11 · [English](../差异口径_pypdf/pypdf_Diff_Counting_Bases_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../懒查询_pypdf/pypdf_懒查询盖住错误_中文版.md"><img src="../懒查询_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[页数是对的，表是错的：pypdf 恢复缓存里写反的元组](../懒查询_pypdf/pypdf_懒查询盖住错误_中文版.md)**

恢复缓存按 `(generation, offset)` 解包，`reader.pages` 的按需扫描把错误盖住，增量 writer 拿到 0 页；两个位置对调就回到 1 页。

<sub>2026-12-11 · [English](../懒查询_pypdf/pypdf_Recovery_Cache_Order_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../审查分级_pypdf/pypdf_三条审查意见_中文版.md"><img src="../审查分级_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 上的三条审查意见：一条留下，一条降级，一条撤回](../审查分级_pypdf/pypdf_三条审查意见_中文版.md)**

`/OpenType` 那条合规、可达、无真实样本，`== "Type1C"` 加兜底就够；撤回的那条当场能复现，错在样本缺 `/Widths`；strict 那条两边都抛 `PdfReadError`，只是先后不同。

<sub>2026-12-09 · [English](../审查分级_pypdf/pypdf_Review_Triage_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../调色板查找_pypdf/pypdf_调色板查找_中文版.md"><img src="../调色板查找_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 7.2.0 的 /Indexed 图：hival 999 抛 ValueError，CMYK base 变成 12,428 B 的 TIFF](../调色板查找_pypdf/pypdf_调色板查找_中文版.md)**

`hival 999` 让 `nb` 归零，切片把查找表截空，`0 != 0` 放行；CMYK base 的图也从 190 B 的 PNG 变成 12,428 B 的 TIFF。两个修复四天后合入，退到 7.1.1 可避开。

<sub>2026-12-01 · [English](../调色板查找_pypdf/pypdf_Indexed_Palette_Lookup_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../间接动作_pypdf/pypdf_间接引用动作字典_中文版.md"><img src="../间接动作_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[动作字典存在间接引用里，add_action 判错了类型](../间接动作_pypdf/pypdf_间接引用动作字典_中文版.md)**

对象语允许间接引用，`add_action()` 却按引用本身的类型判；修完第一道，克隆路径以 null 收尾的 `/Next` 链又露出第二道。

<sub>2026-11-28 · [English](../间接动作_pypdf/pypdf_Indirect_Action_Dictionary_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../加法交换律_pypdf/pypdf_加法交换律_中文版.md"><img src="../加法交换律_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 7.2.0 之前，两个 PageRange 相加，还要看谁写在前面](../加法交换律_pypdf/pypdf_加法交换律_中文版.md)**

排序只比起点，同一个加法换个顺序就抛 `ValueError`；7.2.0 给比较键补上终点，两份包逐文件比下来只差 `pagerange.py`。

<sub>2026-11-27 · [English](../加法交换律_pypdf/pypdf_PageRange_Addition_Order_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../图像缓冲_pypdf/pypdf_图像缓冲区按名字长度_中文版.md"><img src="../图像缓冲_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[一张 4 MB 的 TIFF，pypdf 只当它占了 1 MB](../图像缓冲_pypdf/pypdf_图像缓冲区按名字长度_中文版.md)**

模式名的长度被当成每像素字节数，20 个模式里 13 个对不上；修法改成问 Pillow 这个模式有几个带。

<sub>2026-11-15 · [English](../图像缓冲_pypdf/pypdf_Image_Buffer_Bytes_per_Pixel_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../空裁剪框_pypdf/pypdf_空裁剪框_中文版.md"><img src="../空裁剪框_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[裁剪框写着 null，为什么另外三个框也读不出来](../空裁剪框_pypdf/pypdf_空裁剪框_中文版.md)**

空值让回退链停在 `/CropBox` 这一格；先读一次 `page.cropbox` 能绕过，因为结果被写回了页面字典。

<sub>2026-11-13 · [English](../空裁剪框_pypdf/pypdf_Null_CropBox_Fallback_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../百分号解码_epub_start/epub_中文封面404_中文版.md"><img src="../百分号解码_epub_start/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[中文封面为什么 404](../百分号解码_epub_start/epub_中文封面404_中文版.md)**

请求里是 47 个 ASCII 字符，ZIP 里是 23 字节的中文名；解码要放在入口、走在路径校验前，而且只能做一次。

<sub>2026-11-03 · [English](../百分号解码_epub_start/epub_Why_the_Chinese_Cover_404s_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../负指针_pypdf/pypdf_负指针_中文版.md"><img src="../负指针_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[报错是 −257，文件里写的是 −256](../负指针_pypdf/pypdf_负指针_中文版.md)**

`seek(startxref - 1)` 让报错值比文件里多 1；2025 年那道守卫只装在三处中的一处，而且只认 0。

<sub>2026-11-01 · [English](../负指针_pypdf/pypdf_Negative_Startxref_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../PDF注释_pypdf/pypdf_注释不再压垮栈_中文版.md"><img src="../PDF注释_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[注释不再压垮栈，为什么普通对象又多绕了一次？](../PDF注释_pypdf/pypdf_注释不再压垮栈_中文版.md)**

注释堆积压垮递归，初稿用循环修好；按 review 抽出公共工具后，又碰到另一份优化留下的调用预算。

<sub>2026-10-31 · [English](../PDF注释_pypdf/pypdf_注释不再压垮栈_EN.md)</sub>

</td>
</tr>
</table>

<sub>[← 笔记总目录](../README.md) · [复现代码](../复现代码.md)</sub>
