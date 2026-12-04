<div align="center">

# Agent 与任务执行

ralphex：计划解析、SSE 分发与直播输出。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
<tr>
<td width="88" align="center" valign="top"><a href="../中文路径_ralphex/ralphex_中文计划路径_中文版.md"><img src="../中文路径_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[计划文件叫 `修复登录.md`，ralphex v1.7.0 在动手之前停住](../中文路径_ralphex/ralphex_中文计划路径_中文版.md)**

git 把中文计划名印成八进制 C 引号，门禁把唯一的未跟踪计划算成「别人的改动」；`git stash` 也救不了它。

<sub>2026-11-28 · [English](../中文路径_ralphex/ralphex_Quoted_Plan_Name_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../停读卡死_ralphex/ralphex_SSE停读卡死_中文版.md"><img src="../停读卡死_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[一个停读的 SSE 客户端冻住了 ralphex 的整个 run](../停读卡死_ralphex/ralphex_SSE停读卡死_中文版.md)**

停读的客户端把 TCP 窗口收到零，`Send` 不返回，整个 run 与 5 秒心跳一起冻住；修复把驱逐挪到了写的 deadline。

<sub>2026-11-28 · [English](../停读卡死_ralphex/ralphex_Stalled_SSE_Subscriber_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../空方括号_ralphex/ralphex_空方括号_中文版.md"><img src="../空方括号_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[`[]string` 写在计划里，ralphex 把这行当成做完了](../空方括号_ralphex/ralphex_空方括号_中文版.md)**

字符类后多一个问号，空的 `[]` 也被当成已勾格式，第一轮就跑完；16 行真实任务逐行放回跑了两版。

<sub>2026-11-23 · [English](../空方括号_ralphex/ralphex_Empty_Brackets_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../直播双发_ralphex/ralphex_直播双发_中文版.md"><img src="../直播双发_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[同一行日志，dashboard 收到了两次](../直播双发_ralphex/ralphex_直播双发_中文版.md)**

每行进度从广播器和进度文件各来一次，run 结束整个文件重放；修复用 live 标记与同一锁区。

<sub>2026-11-10 · [English](../直播双发_ralphex/ralphex_Duplicate_Live_Output_EN.md)</sub>

</td>
</tr>
</table>

<sub>[← 笔记总目录](../README.md) · [复现代码](../复现代码.md)</sub>
