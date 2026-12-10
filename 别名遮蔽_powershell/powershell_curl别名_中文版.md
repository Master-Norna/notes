# `curl -sS` 在 PowerShell 5.1 报参数错误：那个 `curl` 是 `Invoke-WebRequest` 的别名

同一条命令，在 Windows 上开两个 PowerShell 各跑一次：

```powershell
curl -sS https://example.com
```

`powershell.exe`（5.1.26100.9818）报：

```
Invoke-WebRequest : A parameter cannot be found that matches parameter name 'sS'.
```

`pwsh.exe`（7.6.10）正常打出 HTML。报错里连 `curl` 三个字都没有，直接写着 `Invoke-WebRequest`——5.1 里的 `curl` 不是 curl。

## `Get-Command` 说的是 Alias，不是程序

在 5.1 里查这个名字：

```powershell
PS> Get-Command curl

Name     CommandType Definition
----     ----------- ----------
curl           Alias Invoke-WebRequest
```

5.1 默认带一批指向 `Invoke-WebRequest` 的别名，`curl`、`wget` 是其中两个。所以 `curl -sS` 实际是 `Invoke-WebRequest -sS`，参数绑定在 `-sS` 上就失败了。`Get-Alias` 能一次列出这些指向：

```powershell
Get-Alias | Where-Object Definition -like 'Invoke-*'
```

7 里同一个名字：

```powershell
PS> Get-Command curl

Name     CommandType Source
----     ----------- ------
curl.exe Application C:\WINDOWS\system32\curl.exe
```

`curl` 现在是 `curl.exe`，Application，本机版本 8.23.0。7 里 `wget` 这个名字也没有了（PATH 里若装了别处的 `wget.exe` 会解析到它，本机没有），`sc` 从 `Set-Content` 的别名换成了 `sc.exe`。`sc` 的后果比 `curl` 更直接：5.1 里 `sc query` 报 `Cannot process command because of one or more missing mandatory parameters: Value.`，7 里它列出所有服务。

| 名字 | 5.1 | 7 |
| --- | --- | --- |
| `curl` | Alias → `Invoke-WebRequest` | Application → `curl.exe` |
| `wget` | Alias → `Invoke-WebRequest` | 没有这个名字 |
| `sc` | Alias → `Set-Content` | Application → `sc.exe` |
| `where` | Alias → `Where-Object`（另有 `where.exe`） | 同 |
| `sort` | Alias → `Sort-Object` | 同 |

`where` 两版都还是别名，而且和 `where.exe` 同时存在。`where powershell` 在 5.1 里没有任何输出——`Where-Object` 把 `powershell` 当成属性名去比；`where.exe powershell` 才列出可执行文件的路径。`where.exe python` 在本机把 PATH 里两个解释器都列出来：

```
E:\聊天记录\.yan\环境\py\Scripts\python.exe
D:\Program Files\python.exe
```

找「这个名字到底会跑到哪个程序」，`where.exe` 比 `Get-Command` 更直接；`Get-Command` 回答「PowerShell 会解析成什么」，`where.exe` 回答「PATH 里有哪些」。

`Invoke-WebRequest` 和 curl 的参数也不通用。curl 的 `-o file` 对应 `-OutFile file`，`-H "K: V"` 对应 `-Headers @{K='V'}`，`-X POST` 对应 `-Method Post`。把 curl 的参数直接贴进来，5.1 会以参数绑定失败告终，7 则交给 `curl.exe` 去理解——两边都不是「一半对、一半错」，而是各自按自己的语法读同一串字符。

同一个页面，两个命令给的东西也不同。`Invoke-WebRequest` 返回对象：`StatusCode` 是 200，`Content` 是 577 个字符的 HTML，`Headers` 可以按键取；`curl.exe` 直接把 HTML 打到标准输出，是字符串或字节。一个进管道能继续取属性，一个要自己解析。选哪个是脚本接口的一部分，不只是名字的问题。

5.1 里 `Get-Alias` 还能看到 `ls`、`cat`、`rm`、`cp`、`mv`、`kill`、`ps`、`tee`、`select`、`foreach` 这一批，都是给交互用的短名。脚本里用它们，读的人要先在脑子里替换一次，跨平台时再替换一次；写全名只多几个字符，省掉这两次。

## 名字先过解析器，程序排在最后

PowerShell 找一条命令的顺序是 Alias、Function、Cmdlet、Application。别名排在最前，所以 5.1 的 `curl` 永远轮不到 `C:\Windows\System32\curl.exe`。`Get-Command -All` 能看到两层：

```
5.1: curl（Alias）、curl.exe（Application）
7:   curl.exe（Application）
```

![同一个 curl：5.1 停在 ① Alias，函数和 curl.exe 都轮不到；7 的 ① 是空的，定义函数就停在 ②，不定义就落到 ④ 的 curl.exe](assets/fig1_resolution.png)

7 里虽然没有 `curl` 别名，函数仍然可以盖住 `curl.exe`：

```powershell
PS> function curl { "function wins" }
PS> curl
function wins
```

5.1 里同一段函数盖不住：别名排在函数前面，`curl` 仍然进 `Invoke-WebRequest`，报缺 `Uri`。同一行 `function curl`，在两个版本里一个生效、一个被别名吃掉，这就是解析顺序的实际样子。

要的是 curl 程序，就写 `curl.exe`：

```powershell
curl.exe -sS -o NUL -w "%{http_code}" https://example.com
```

5.1 里也可以只在当前会话把别名删掉：

```powershell
Remove-Item Alias:curl
```

删完再查，`curl` 变成 Application，`-sS` 能用了。这个改动不落盘，关掉窗口就恢复。它解决的是「当前会话」，不解决别人机器上的脚本。

想用 `Set-Alias` 把名字改指到 `curl.exe`，两个版本的结果又不一样。7 里可以直接 `Set-Alias curl curl.exe`，新建一条别名就能用；5.1 里同一句报错：

```
The AllScope option cannot be removed from the alias 'curl'.
```

`curl` 这条内置别名带着 `AllScope`，不能原地改指，得先 `Remove-Item Alias:curl` 再建。别名不是普通变量，它的选项也参与解析。`(Get-Command curl).Options` 在 5.1 里就显示 `AllScope`，7 里是空的。

`-NoProfile` 跳过的只是用户 profile，内置别名照样在。前面这些测试全部用 `-NoProfile` 跑，5.1 的 `curl` 依然解析成 `Invoke-WebRequest`——别名是引擎初始化时建的，不靠 profile。

`Get-Alias` 在本机数到 153 条（5.1）和 135 条（7），这是含模块加载的全量，不是默认表；默认表里那几十条才是每个会话一开始就有的。数量会随模块变，看 `Get-Command` 比记数量可靠。

URL 里的 `&` 是另一处。5.1 里 `curl.exe -sS https://example.com/?a=1&b=2` 直接是语法错误：

```
The ampersand (&) character is not allowed. The & operator is reserved for future use; wrap an ampersand in double quotation marks ("&") to pass it as part of a string.
```

7 里同一个 `&` 有了新身份：作业控制符。同一条命令不会报语法错，而是把 `curl.exe` 那一半当后台作业跑起来，`b=2` 单独当一条命令去找。两边都加引号（`'https://example.com/?a=1&b=2'`）才一致。

`%` 也是别名，指 `ForEach-Object`。`curl.exe -w %{http_code}` 不加引号时，`%` 先被 PowerShell 当成别名，参数解析在到达 curl 之前就报 `outputFormat` 错；写成 `-w "%{http_code}"` 才是交给 curl 的。命令行里的每个符号先过一遍 PowerShell 的解析器，再轮到程序。

脚本要同时跑两个版本时，先看 `$PSVersionTable.PSEdition`：5.1 是 `Desktop`，7 是 `Core`。名字解析的差别跟着 Edition 走，不跟小版本号走。

## 反过来的坑：7 里也不一定是 curl 的参数

把 5.1 能跑的那句搬到 7：

```powershell
curl -Uri https://example.com -UseBasicParsing
```

5.1 走 `Invoke-WebRequest`，返回 `StatusCode 200`、`Content` 577 个字符。7 里 `curl` 是 `curl.exe`，`-Uri` 被 curl 拆成短选项 `-U` 加参数 `ri`，`-U` 是代理用户，于是卡在 `Enter proxy password for user 'seBasicParsing'`。同一句命令，两边都不是「你脑子里那套参数」。

两者的错误模型也不同：`curl.exe` 失败时给非零退出码，脚本要查 `$LASTEXITCODE`；`Invoke-WebRequest` 失败时抛异常，走 `try/catch` 或 `-ErrorAction`。把外部程序那套「看退出码」的思路带进 PowerShell，要自己接住 `$LASTEXITCODE`，否则失败会被当成成功。

这也是别名存在的代价：`Invoke-WebRequest` 的输出是对象（`StatusCode`、`Content`、`Headers`），curl 的输出是字节流；前者要 `-UseBasicParsing` 才不依赖 IE 引擎，后者本来就不需要。贴一段 curl 命令进 PowerShell，得到的往往不是同一个程序，而是同名的一层壳。

管道还会再叠一层。5.1 的 `$OutputEncoding` 是 `us-ascii`，7 是 `utf-8`（微软在「Differences between Windows PowerShell 5.1 and PowerShell 7.x」里把它列为 breaking change）。这意味着 5.1 里 `curl.exe` 抓回来的字节进管道时，非 ASCII 会按 ASCII 编码压成 `?`；`curl.exe` 本身没问题，问题在它下游。要拿原始字节，重定向到文件或显式 `[Console]::OutputEncoding` 设 UTF-8，别让默认值替你决定。

脚本里最常见的需求是下载一个文件再校验：

```powershell
curl.exe -sSL -o tool.zip https://example.com/tool.zip
(Get-FileHash tool.zip -Algorithm SHA256).Hash
```

这两行在 5.1 与 7 里都能跑，前提是 PATH 里有 `curl.exe`——Windows 10 build 17063 起系统自带，路径是 `C:\Windows\System32\curl.exe`（微软 2018 年 1 月的公告 [Tar and Curl Come to Windows!](https://devblogs.microsoft.com/commandline/tar-and-curl-come-to-windows/)）。换成 `Invoke-WebRequest -OutFile` 也能下载，但 5.1 的默认解析走 IE 引擎，`-UseBasicParsing` 要显式加；7 里默认已是 BasicParsing。

`ps` 也一样。两版 PowerShell 里 `ps` 都是 `Get-Process` 的别名，`kill` 是 `Stop-Process`；到 Linux 上的 pwsh，`ps` 本该是系统程序。脚本写 `ps` 还是 `Get-Process`，决定了它在哪个平台上是同一个意思。

## 写脚本时先问一句它是什么

跨版本、跨机器的脚本里，`curl` 这个名字不够明确。`#requires -Version 7` 只能挡住版本，挡不住名字解析；同一个 7.x 里，profile 或函数仍然可能改掉 `curl`。写之前先 `Get-Command curl`：`CommandType` 是 `Alias` 就说明它指向别的命令，`Definition` 写着指向谁。要 curl 的行为就写 `curl.exe`，要 PowerShell 对象就用 `Invoke-WebRequest` 自己的参数；两者的参数不通用，混着写时，报错里出现的名字往往不是你以为的那个程序——名字先过解析器，程序才有机会出场。
