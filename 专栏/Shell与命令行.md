<div align="center">

# Shell 与命令行

Nushell：字节、日期、方差与 math log。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
<tr>
<td width="88" align="center" valign="top"><a href="../对数定义域_nushell_math_log/nushell_math_log_中文版.md"><img src="../对数定义域_nushell_math_log/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[math log 底数取 1 返回 inf：Nushell 0.116.1 放过了 1、∞ 和 NaN](../对数定义域_nushell_math_log/nushell_math_log_中文版.md)**

底数 1、`inf`、`NaN` 三处都不报错；首稿补了 1 与 NaN，review 指出同一个判据还漏正无穷。

<sub>2026-10-31 · [English](../对数定义域_nushell_math_log/Nushell_Math_Log_Domain_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../字节删除_nushell_bytes/nushell_bytes_remove_中文版.md"><img src="../字节删除_nushell_bytes/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[bytes remove --end 没找到模式，nushell 删掉了开头的一段字节](../字节删除_nushell_bytes/nushell_bytes_remove_中文版.md)**

扫描跳过的前缀没补回，未命中却删了第一个字节；首稿修好结果，review 要求换掉那条出过两次问题的游标。

<sub>2026-10-31 · [English](../字节删除_nushell_bytes/Nushell_Bytes_Remove_Prefix_Loss_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../日期差_nushell_datetime/nushell_负天数消失以后_中文版.md"><img src="../日期差_nushell_datetime/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[负天数消失以后，review 又找到了一个问题](../日期差_nushell_datetime/nushell_负天数消失以后_中文版.md)**

初稿消掉负号，review 发现原来正确的「28 天」被换成了「1 个月」；三版一起留下。

<sub>2026-10-30 · [English](../日期差_nushell_datetime/nushell_负天数消失以后_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../方差稳定性_nushell_variance/nushell_math_variance_中文版.md"><img src="../方差稳定性_nushell_variance/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[方差怎么会是 −32？](../方差稳定性_nushell_variance/nushell_math_variance_中文版.md)**

旧实现给 −32；两遍法算对这组，换一组又不对。六种算法同输入挨个跑，看误差从哪一步冒出来。

<sub>2026-10-23 · [English](../方差稳定性_nushell_variance/Nushell_Math_Variance_EN.md)</sub>

</td>
</tr>
</table>

<sub>[← 笔记总目录](../README.md) · [复现代码](../复现代码.md)</sub>
