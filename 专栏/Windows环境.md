<div align="center">

# Windows 环境

Windows 上的环境实录：读脚本与写文件的编码、解释器、终端、行尾、命令别名、执行策略、下载进度、环境变量、码页、备份退出码、zip 文件名编码与条目分隔符、路径长度上限、路径通配符、JSON 序列化深度与数字类型、CSV 空行。都是实机踩出来的，每篇附一条能跑的自查。

18 篇，中英双语；已发篇目收在 [CSDN 专栏「Windows环境」](https://blog.csdn.net/MsterNZ/category_13231626.html)。

<sub>[← 笔记总目录](../README.md)</sub>

</div>

<table>
<tr>
<td width="88" align="center" valign="top"><a href="../编码_powershell/powershell51_UTF8无BOM脚本_中文版.md"><img src="../assets/collections/win-enc.svg" width="64"></a></td>
<td valign="top">

**[PowerShell 5.1 读 UTF-8 无 BOM：`E:\项目` 变成 `E:\椤圭洰`](../编码_powershell/powershell51_UTF8无BOM脚本_中文版.md)**

奇数个汉字吞掉下一个字节，脚本成功跑完，什么都没做

<sub>2026-12-04 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/171871883)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../解释器_python/windows_python_四个入口_中文版.md"><img src="../assets/collections/win-py.svg" width="64"></a></td>
<td valign="top">

**[`where python` 两个，`py -0p` 三行：Python 分四个入口](../解释器_python/windows_python_四个入口_中文版.md)**

PATH、注册表、环境变量、uv 目录，四本账各找各的解释器

<sub>2026-12-05 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/171901015)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../默认终端_windows/windows_终端回落_conhost_中文版.md"><img src="../assets/collections/win-term.svg" width="64"></a></td>
<td valign="top">

**[所有终端变回 conhost 黑框：别名与两个 GUID 都没了](../默认终端_windows/windows_终端回落_conhost_中文版.md)**

两级委派与三处零件：包注册、`wt.exe` 别名、`%%Startup` 两个值

<sub>2026-12-05 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/171939300)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../行尾_autocrlf/windows_git_行尾_中文版.md"><img src="../assets/collections/win-crlf.svg" width="64"></a></td>
<td valign="top">

**[Windows 上克隆下来，同一个文件的 SHA-256 变了](../行尾_autocrlf/windows_git_行尾_中文版.md)**

同一份 blob，检出时 LF 换成 CRLF；`-text` 让字节跟着 commit 走

<sub>2026-12-07 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172030095)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../写出编码_powershell/powershell_写文件编码_中文版.md"><img src="../assets/collections/win-write.svg" width="64"></a></td>
<td valign="top">

**[PowerShell 5.1 的三套默认编码：`Out-File` 写 UTF-16，`Set-Content` 写 GBK，`Export-Csv` 写 ASCII](../写出编码_powershell/powershell_写文件编码_中文版.md)**

同一行 `中文` 三种落盘结果；下游 Python 前两种抛错，第三种静默丢字

<sub>2026-12-07 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172240244)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../别名遮蔽_powershell/powershell_curl别名_中文版.md"><img src="../assets/collections/win-alias.svg" width="64"></a></td>
<td valign="top">

**[`curl -sS` 在 5.1 报参数错误：那个 `curl` 是 `Invoke-WebRequest` 的别名](../别名遮蔽_powershell/powershell_curl别名_中文版.md)**

别名排在函数与程序之前，5.1 的 `curl` 永远轮不到 `curl.exe`

<sub>2026-12-09 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172187451)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../脚本禁用_npm/powershell_npm脚本禁用_中文版.md"><img src="../assets/collections/win-npm.svg" width="64"></a></td>
<td valign="top">

**[npm 报「已禁用脚本运行」：PowerShell 把 npm 解析到了 npm.ps1](../脚本禁用_npm/powershell_npm脚本禁用_中文版.md)**

执行策略与下载标记各拦各的，`npm.cmd` 就在同一个目录里

<sub>2026-12-14 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172563189)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../下载慢_iwr/powershell_iwr进度条_中文版.md"><img src="../assets/collections/win-iwr.svg" width="64"></a></td>
<td valign="top">

**[同一个 30 MB，PowerShell 5.1 的 Invoke-WebRequest 跑 12.9 秒：进度条吃掉的](../下载慢_iwr/powershell_iwr进度条_中文版.md)**

时间花在进度条渲染上，不在网络上；一行 `SilentlyContinue` 就够

<sub>2026-12-14 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172621643)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../环境变量_setx/powershell_setx环境变量_中文版.md"><img src="../assets/collections/win-setx.svg" width="64"></a></td>
<td valign="top">

**[setx 报了成功，当前窗口却看不到：环境块是启动时的快照](../环境变量_setx/powershell_setx环境变量_中文版.md)**

注册表写了，当前进程与子进程都看不到；新开一个终端才有

<sub>2026-12-14 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/173373222)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../乱码_码页/powershell_码页乱码_中文版.md"><img src="../assets/collections/win-cp.svg" width="64"></a></td>
<td valign="top">

**[原生命令输出的 UTF-8 中文，PowerShell 5.1 和 7 都读成乱码：chcp 65001 不管用](../乱码_码页/powershell_码页乱码_中文版.md)**

解码认的是 `[Console]::OutputEncoding`，`chcp 65001` 改不动它

<sub>2026-12-14 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172502204)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../退出码_robocopy/robocopy_退出码_中文版.md"><img src="../assets/collections/win-exit.svg" width="64"></a></td>
<td valign="top">

**[robocopy 复制成功却退出码 1：`-ne 0` 的检查把成功判成失败](../退出码_robocopy/robocopy_退出码_中文版.md)**

退出码是位标志：0 到 7 都算干完，≥8 才是真错；第一次成功复制恰好是 1

<sub>2026-12-17 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/173338722)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../文件名乱码_zip/zip_文件名乱码_中文版.md"><img src="../assets/collections/win-zip.svg" width="64"></a></td>
<td valign="top">

**[zip 解压乱码：同一个压缩包，资源管理器和 Python 解出不同的名字](../文件名乱码_zip/zip_文件名乱码_中文版.md)**

规范只硬约定 bit 11；没置位时各家各按各的表解——同一个 Expand-Archive，5.1 和 7 坏得相反

<sub>2026-12-17 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172684995)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../路径上限_260/windows_路径260_中文版.md"><img src="../assets/collections/win-maxpath.svg" width="64"></a></td>
<td valign="top">

**[Windows 路径 260 字符上限：文件明明在，Python 却报 No such file or directory](../路径上限_260/windows_路径260_中文版.md)**

可用上限其实是 259；超限路径上多数工具只报「找不到」，git 是唯一说实话的

<sub>2026-12-17 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172787023)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../通配符路径_powershell/powershell_路径通配符_中文版.md"><img src="../assets/collections/win-glob.svg" width="64"></a></td>
<td valign="top">

**[目录明明在、Test-Path 说不存在，Remove-Item 还删错了目录：PowerShell 路径里的 `[ ]` 是通配符](../通配符路径_powershell/powershell_路径通配符_中文版.md)**

字符类只收集合里的一个字符；无近似名时说「不存在」，有诱饵时读、进、删全落在诱饵上

<sub>2026-12-18 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172886387)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../JSON深度_powershell/powershell_JSON深度_中文版.md"><img src="../assets/collections/win-json.svg" width="64"></a></td>
<td valign="top">

**[ConvertTo-Json 的 -Depth 默认是 2：第三层起的对象变成 "@{d=1}" 字符串，5.1 连警告都没有](../JSON深度_powershell/powershell_JSON深度_中文版.md)**

截断处不报错也不丢弃，换成对象自己的字符串形式；5.1 完全静默，7.1 起才有一条警告

<sub>2026-12-18 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172941372)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../JSON数字_powershell/powershell_JSON数字_中文版.md"><img src="../assets/collections/win-jsonnum.svg" width="64"></a></td>
<td valign="top">

**[ConvertFrom-Json 的数字：5.1 给 Decimal、7 给 Double，`0.1+0.2 -eq 0.3` 从 True 翻成 False](../JSON数字_powershell/powershell_JSON数字_中文版.md)**

打印输出两壳一模一样，差别只在 -eq 比较里显形；金额脚本从 5.1 迁 7 会静默变样

<sub>2026-12-18 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172834933)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../csv空行_python/python_csv空行_中文版.md"><img src="../assets/collections/win-csv.svg" width="64"></a></td>
<td valign="top">

**[Python csv 模块：不写 `newline=''`，Windows 上每行结尾变 `\r\r\n`，读回 3 行成 6 行](../csv空行_python/python_csv空行_中文版.md)**

csv 写 `\r\n`、文本层再翻一次，多出的 `\r` 被读成空行；Linux 上字节完全相同

<sub>2026-12-18 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172743293)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="../zip分隔符_powershell/powershell_zip分隔符_中文版.md"><img src="../assets/collections/win-zsep.svg" width="64"></a></td>
<td valign="top">

**[Compress-Archive 5.1：zip 条目分隔符用反斜杠，Windows 解着没事、Linux 解出带字面 `\` 的文件名](../zip分隔符_powershell/powershell_zip分隔符_中文版.md)**

ZIP 规范用 `/`、5.1 写 `\`：Windows 解压层自己消化掉，包到 Linux 目录树全丢

<sub>2026-12-18 · [CSDN](https://blog.csdn.net/MsterNZ/article/details/172997870)</sub>

</td>
</tr>
</table>

<sub>[← 笔记总目录](../README.md)</sub>
