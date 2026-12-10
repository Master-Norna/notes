<div align="center">

# PDF 与文档

pypdf 与 epub-start：对象语、页面框、图像与 EPUB 里的中文路径，以及在别人的 PR 上把意见分成留下、降级、撤回。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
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
