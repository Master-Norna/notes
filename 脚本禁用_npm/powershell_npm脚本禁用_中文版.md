# npm 报「已禁用脚本运行」：PowerShell 把 npm 解析到了 npm.ps1

敲 `npm -v`，得到这个（实测：`-ExecutionPolicy Restricted` 的子进程）：

```
npm: 无法加载文件 D:\Program Files\npm.ps1，因为此系统上已禁用脚本运行。有关详细信息，请参阅 https://go.microsoft.com/fwlink/?LinkID=135170. 处的 about_Execution_Policies。
```

Windows PowerShell 5.1 用英语说同一件事，错误编号是 `PSSecurityException`：

```
npm : File D:\Program Files\npm.ps1 cannot be loaded because running scripts is disabled on this system. For more information, see about_Execution_Policies at https:/go.microsoft.com/fwlink/?LinkID=135170.
    + CategoryInfo          : SecurityError: (:) [], PSSecurityException
    + FullyQualifiedErrorId : UnauthorizedAccess
```

答案一句话：PowerShell 里 `npm` 这个名字解析到的是 `npm.ps1`——它是脚本，不是批处理文件；脚本要过执行策略与下载标记两道关，而同一个目录里的 `npm.cmd` PowerShell 偏不去捡。急的话，`npm.cmd -v` 先过去。

机器是 Windows 11 26H2（build 26300.10251），`powershell.exe` 5.1.26100.10248、`pwsh` 7.6.11，node v22.23.3、npm 10.9.9。本机执行策略是 RemoteSigned，`npm.ps1` 没有下载标记，`npm -v` 在这里是好的；会被咬的是默认 Restricted 的机器、被公司 GPO 锁住的机器，和带了标记的、你下载的脚本。

## 为什么 npm 会落到 npm.ps1

敲 `npm` 时，PowerShell 实际捡到的是这个；`Get-Command npm -All` 把三个都列出来：

```
CommandType    Name    Version Source
-----------    ----    ------- ------
ExternalScript npm.ps1         D:\Program Files\npm.ps1
Application    npm.cmd 0.0.0.0 D:\Program Files\npm.cmd
Application    npm     0.0.0.0 D:\Program Files\npm
```

同一目录三个文件：一个 PowerShell 脚本、一个批处理、一个 bash 脚本（无扩展名的 `npm`，头注释写着给 cygwin/mingw 系 shell 用）。PowerShell 捡到的是脚本。

为什么 .ps1 赢过 .cmd？造一对对照文件：`foo.ps1` 与 `foo.cmd` 放同一目录，目录置于 PATH 前部：

```powershell
mkdir $env:TEMP\foo-prec
Set-Content $env:TEMP\foo-prec\foo.cmd '@echo FROM-CMD'
Set-Content $env:TEMP\foo-prec\foo.ps1 'Write-Output FROM-PS1'
$env:PATH = "$env:TEMP\foo-prec;" + $env:PATH
(Get-Command foo).Source
foo
```

5.1 与 7 都解析到 `foo.ps1`，运行 `foo` 输出 `FROM-PS1`。再看 `PATHEXT`，里面没有 `.PS1`：

```
COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC;.CPL
```

所以这不是 PATHEXT 的顺序问题。PowerShell 按目录逐个扫 PATH，同一个目录里 `.ps1` 赢过 `.cmd`（`.bat` 也一样输）；跨目录时反过来，`foo.cmd` 放一个目录、`foo.ps1` 放另一个目录，PATH 里靠前的目录赢，两个目录换个位置，赢的也跟着换。规则一句话：**哪个目录先赢由 PATH 的顺序定；同一个目录里，.ps1 赢过 .cmd**。

`npx` 同款，解析到 `npx.ps1`。yarn 与 pnpm 本机没有装，未测。

## 关卡一：执行策略

[about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) 文档写着：Restricted 是 Windows 客户端的默认执行策略，「允许个别命令，但不允许脚本」；所有作用域都是 Undefined 时，生效的就是 Restricted。Restricted 拦的是 PowerShell 脚本——.ps1、.psm1、.ps1xml、配置文件；`.cmd` 是批处理，不在这份名单里，关对它不存在。

还有一种是公司 GPO：「Turn on Script Execution」策略设为禁用，脚本就不运行，等价于 Restricted，而且它覆盖所有作用域的策略——CurrentUser 自己设成 RemoteSigned 也盖不过它。这类报错很少是 npm 自己变了，多是机器变了：新电脑什么都不设就是 Restricted，公司域策略一更新也可能把脚本执行整个关掉。

复现不用改系统设置，起个子进程就行：

```powershell
powershell -NoProfile -ExecutionPolicy Restricted -Command "npm -v"
```

退出码 1，报错是文首 5.1 那段。同样的子进程，命令换成 `npm.cmd -v`：

```powershell
powershell -NoProfile -ExecutionPolicy Restricted -Command "npm.cmd -v"
# 10.9.9
```

批处理照常过去。同一个 npm，从 cmd.exe 里调也是过去的：cmd 按 PATHEXT 解析——上一节那张表，里面没有 `.PS1`，它捡到的是 `npm.cmd`；实测 `cmd /c npm -v` 输出 10.9.9。这道关只存在于 PowerShell 的加载路径上。

策略若是 AllSigned，npm.ps1 同样被拦——它没有签名；两壳实测退出码都是 1，文案换成 `not digitally signed`（未进行数字签名），与下一节的 MOTW 关是同一句。

顺手看本机的策略清单：

```
        Scope ExecutionPolicy
        ----- ---------------
MachinePolicy       Undefined
   UserPolicy       Undefined
      Process          Bypass
  CurrentUser    RemoteSigned
 LocalMachine       Undefined
```

本机（5.1）CurrentUser 是 RemoteSigned，GPO 两级都是 Undefined；Process 显示 Bypass 是复现进程带 `-ExecutionPolicy Bypass` 启动的关系。7 的 RemoteSigned 在 LocalMachine 一级。

策略之间还有先后：GPO 那两级（MachinePolicy/UserPolicy）覆盖一切；往下 Process 优先于 CurrentUser，CurrentUser 优先于 LocalMachine。`Set-ExecutionPolicy` 成功返回而生效策略没变，先看 GPO，再看是不是被更高优先级的作用域盖住了。

## 关卡二：下载标记 MOTW

RemoteSigned 不拦本地脚本，但拦「从互联网下载」的未签名脚本。文档里有一句：IE、Edge 这类程序会给下载的文件加一个备用数据流（ADS），把文件标记为来自互联网；标记叫 `Zone.Identifier`，里面的 `ZoneId=3` 一行代表互联网。

给一个无害脚本挂上标记再跑：

```powershell
$p = "$env:TEMP\hello.ps1"
Set-Content -LiteralPath $p -Value 'Write-Output ("OK-RAN")' -Encoding ASCII
Set-Content -LiteralPath $p -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3`r`n"

powershell -NoProfile -ExecutionPolicy RemoteSigned -File $p
# 被拦：not digitally signed / 未进行数字签名，退出码 1

Unblock-File -LiteralPath $p
powershell -NoProfile -ExecutionPolicy RemoteSigned -File $p
# OK-RAN，退出码 0
```

上面挂标记的写法是 `Set-Content -Stream`，模拟浏览器下载时写入的那个流。

两壳实测都被拦。5.1 报 `The file ... is not digitally signed. You cannot run this script on the current system.`，7 报 `文件 ... 未进行数字签名。无法在当前系统上运行此脚本。`——和关卡一那句 `running scripts is disabled`（已禁用脚本运行）不是一句。

两个细节。一，起决定作用的是 `ZoneId=3` 这一行：只有 `Zone.Identifier` 流、没有这一行，不会触发拦截——复现脚本第一版没写它，没复现，补上才拦。二，不是所有下载器都打标记：文档点名 `curl.exe`、`Invoke-RestMethod`、`Invoke-WebRequest`，用它们下载的文件可能不带标记。

查一个文件带没带标记，`Get-Item` 的 `-Stream` 参数直接读出来：带标记的文件按 `-Stream Zone.Identifier` 查，得到 `[ZoneTransfer]` 与 `ZoneId=3` 的内容；没标记的文件按 `-Stream *` 查，只有默认流 `:$DATA`。

本机的 `npm.ps1` 没有标记，所以本机的 RemoteSigned 不拦它；这道关咬的是你从浏览器下载回来的脚本。

## 两种文案，一条绕路

![敲下 npm：解析落在 npm.ps1；Restricted 与 MOTW 是两道独立的关卡，各报一种文案；npm.cmd 是两道关都不过的绕路](assets/fig1_resolution_gates.png)

| 触发条件 | 5.1 文案 | 7 文案 | 对策 |
| --- | --- | --- | --- |
| 执行策略 Restricted（客户端默认或 GPO 禁用） | running scripts is disabled | 已禁用脚本运行 | `npm.cmd` 或改策略 |
| 执行策略 AllSigned（npm.ps1 没有签名） | not digitally signed | 未进行数字签名 | `npm.cmd` |
| RemoteSigned 且文件带 MOTW（ZoneId=3） | not digitally signed | 未进行数字签名 | `Unblock-File` |

报错的语言也不固定：本机 5.1 子进程的 CurrentUICulture 是 en-US、7 的是 zh-CN，所以 5.1 报英语、7 报中文。搜报错时两种语言都搜一遍。

撞上这个报错，三条命令能定位：`Get-Command npm` 看它解析到了什么，`Get-ExecutionPolicy` 看生效的是哪条策略，`Get-Item -Stream Zone.Identifier` 看文件带没带标记。

## 四条路，各自的边界

| 修法 | 改的是什么 | 边界 |
| --- | --- | --- |
| 写 `npm.cmd` | 命令的写法 | 两道关都过；但每次调用多敲两个字符 |
| `Unblock-File` | 单个文件的下载标记 | 只开 MOTW 关；对 Restricted 无效 |
| `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | 这个用户的脚本规则，落注册表 | MOTW 关还在；GPO 机器上盖不过 |
| 子进程 `-ExecutionPolicy Bypass` | 一个会话的策略 | 关窗即失效 |

选哪条，看撞上的是哪道关、机器是谁的。撞 MOTW，`Unblock-File` 是对症的修法；标记跟着文件走，解掉一次，同一文件就不再拦——上面实测里解开就跑。撞 Restricted 且机器是自己的，RemoteSigned 是开发机上的常见配置——文档的口径是执行策略属于纵深防御、不是安全边界，它照样拦从互联网下载的未签名脚本，只放行本地脚本。公司机器上策略多半被 GPO 锁着，设置命令可以成功、生效策略不变；这时候 `npm.cmd` 是不必求人的一条路。

## 先问它解析到了什么

报错只说脚本被禁用，没说这条命令为什么成了脚本。`Get-Command npm` 给出另一半：它解析到 `npm.ps1`，就要过关；解析到 `npm.cmd`，就不关它的事。知道了这半，改策略还是改调用，才有得选。
