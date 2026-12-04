<div align="center">

# Python 工程工具

pdm、isort、pathspec：锁文件、导入排序与路径匹配。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
<tr>
<td width="88" align="center" valign="top"><a href="../pylock本地工件_pdm/pdm_pylock本地工件_中文版.md"><img src="../pylock本地工件_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pylock 里写了本地 wheel，PDM 2.29.5 还是去查 DNS：离线安装直接失败](../pylock本地工件_pdm/pdm_pylock本地工件_中文版.md)**

`path` 在读取函数里根本没人读，离线安装照样查 DNS；补上位置后又冒出 unearth 只认链接的最后一段。

<sub>2026-11-06 · [English](../pylock本地工件_pdm/PDM_Pylock_Local_Artifact_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../子目录定位_pdm/pdm_锁文件叫child打开却是parent_中文版.md"><img src="../子目录定位_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[锁文件里叫 child，打开却是 parent](../子目录定位_pdm/pdm_锁文件叫child打开却是parent_中文版.md)**

入口、读入端的哈希、写出端的目录，十月最后一周补了三处；按发生的顺序用真实 PDM 跑一遍。

<sub>2026-10-31 · [English](../子目录定位_pdm/PDM_Lockfile_Subdirectory_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../后端参数_pathspec/pathspec_装了加速库规则却不认了_中文版.md"><img src="../后端参数_pathspec/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[装了加速库，同一条规则却不认了](../后端参数_pathspec/pathspec_装了加速库规则却不认了_中文版.md)**

装上原生后端，同一条忽略大小写的正则从 True 变成 False；维护者要求能表达的参数继续走原生。

<sub>2026-10-31 · [English](../后端参数_pathspec/pathspec_装了加速库规则却不认了_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../锁文件哈希_pdm/pdm_锁文件里的哈希去哪了_中文版.md"><img src="../锁文件哈希_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[锁文件里明明有哈希，PDM 为什么说没有？](../锁文件哈希_pdm/pdm_锁文件里的哈希去哪了_中文版.md)**

写出、读入、再导出，两种结果都从同一个空列表开始；七行修复补在读入处，而不是两个出口。

<sub>2026-10-29 · [English](../锁文件哈希_pdm/PDM_Archive_Hashes_Roundtrip_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../导入排序语义_isort/isort_noqa去哪了_中文版.md"><img src="../导入排序语义_isort/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[isort 格式化一遍，两条 F401 回来了](../导入排序语义_isort/isort_noqa去哪了_中文版.md)**

十来种折行模式里只有 grid 的注释全靠折行分支接住，语句不超宽就没人管它。

<sub>2026-10-29 · [English](../导入排序语义_isort/Isort_Two_F401s_Are_Back_EN.md)</sub>

</td>
</tr>
</table>

<sub>[← 笔记总目录](../README.md) · [复现代码](../复现代码.md)</sub>
