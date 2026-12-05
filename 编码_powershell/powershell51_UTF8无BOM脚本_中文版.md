# PowerShell 5.1 读 UTF-8 无 BOM 的 .ps1：E:\项目 变成 E:\椤圭洰，奇数个汉字还会吞掉下一个字符

一份 UTF-8 无 BOM 的 `.ps1`，第一行是 `$Dir = 'E:\项目\Note'`。同一个文件，`pwsh` 7 里 `$Dir` 是 `E:\项目\Note`，`powershell.exe` 里是 `E:\椤圭洰\Note`。`Test-Path` 返回 False，脚本不报错，一路跑到结束，什么都没做。

把这一行换成 `'新建文件夹'`，它连跑都跑不起来，报的是 `The string is missing the terminator: '.`，指的行号却是下一行。

两种表现，一个原因：Windows PowerShell 5.1 读脚本文件时按系统 ANSI 代码页解码，简体中文机器上是 GBK（936）；PowerShell 7 按 UTF-8。汉字三个字节、GBK 两个字，切法错开以后，最后剩下的那半个字节会把后面的字节一起吃掉——吃掉引号就是解析失败，吃掉反斜杠就是路径变了，什么都不报。

机器是 Windows 11 26100：`powershell.exe` 5.1.26100.9818，`pwsh` 7.6.10。

## 两个 powershell.exe 不是同一个引擎

`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` 是 5.1，跑在 .NET Framework 上（CLR 4.0.30319）；`C:\Program Files\PowerShell\7\pwsh.exe` 是 7.6.10，跑在 .NET 10 上（实测 10.0.15）。两条代码线从 2018 年分家，之后各自演进，装文件、读脚本、写文件这三件事上的默认值，一条都不相同。

先只说读脚本这一条。7 假设源文件是 UTF-8；5.1 假设是系统 ANSI 代码页，简体中文机器上是 [GBK（936）](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers)。这一条写在 [about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding) 里：脚本要用非 ASCII 字符，就存成 UTF-8 带 BOM；没有 BOM，Windows PowerShell 按旧的 ANSI 代码页解释它。

## 同一个文件，两个引擎读出来不一样

造一份最小的：一行，一个带中文的字符串，存成 UTF-8 无 BOM。

```
# C:\tmp\t.ps1
$Dir = 'E:\项目\Note'
```

存的时候用 `[IO.File]::WriteAllText($path, $src, [Text.UTF8Encoding]::new($false))`，那个 `$false` 就是「不要 BOM」。用记事本、VS Code 默认保存出来的也是这个样子。

下面这段只把文件解析一遍，不执行，所以不会碰任何路径：

```powershell
$t = $null; $e = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    'C:\tmp\t.ps1', [ref]$t, [ref]$e)
$ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.StringConstantExpressionAst] },
             $true) | ForEach-Object { $_.Value }
"PARSE_ERRORS=$($e.Count)"
```

两个引擎各跑一遍，同一份文件：

```
5.1 → E:\椤圭洰\Note
7   → E:\项目\Note
```

两边的 `PARSE_ERRORS` 都是 0。语法没错，值错了，这才是难查的地方——脚本「成功」跑完。

`E:\椤圭洰\Note` 不是随手变的。`项` 的 UTF-8 是 `E9 A1 B9`，`目` 是 `E7 9B AE`，六个字节连在一起；GBK 从 `E9` 开始每两个字节认一个字：`E9A1` 是 `椤`，`B9E7` 是 `圭`，`9BAE` 是 `洰`。三个字，六个字节，一个不多一个不少，正好切完，所以反斜杠和 `Note` 都原样留着，只是路径变成了另一个目录。

## 汉字三个字节，GBK 两个字，切法从第三个字开始错开

![同一串字节，UTF-8 按 3 字节切、GBK 按 2 字节切，错开之后最后一个字节把反斜杠一起吃掉了](assets/fig1_bytes.png)

三个字节对一个字，两个字节对一个字，3 和 2 的最小公倍数是 6。也就是说每两个汉字之后，两边重新对齐一次；写到第三个汉字，GBK 那边就多出半个字节，必须从后面的字节里再借一个来凑对。

借到的是谁，就是谁倒霉。这一次借的是收尾引号。

把汉字个数从 1 数到 6，每个单独存一个文件、单独解析，5.1 的结果是这样：

| 源码 | 汉字个数 | 5.1 读成 | 解析错误 |
| --- | --- | --- | --- |
| `'中'` | 1 | `涓?` | 1 |
| `'中文'` | 2 | `涓` + 一个私用区字符 + `枃` | 0 |
| `'文件夹'` | 3 | `鏂囦欢澶?` | 1 |
| `'新建文件'` | 4 | `鏂板缓鏂囦欢` | 0 |
| `'新建文件夹'` | 5 | `鏂板缓鏂囦欢澶?` | 1 |
| `'新建文件夹备'` | 6 | `鏂板缓鏂囦欢澶瑰` | 0 |

奇数次就多半个字节，偶数次刚好切完。日常代码里两种都有：`备份目录`（4 个）、`测试报告`（4 个）没事，`新建文件夹`（5 个）、`日志归档表`（5 个）就出事。同一个项目里有的脚本好好的、有的全乱，差别可能只是某个目录名凑巧是四个字。

## 被吃掉的字节，落到四个地方

GBK 的尾字节可以是 `0x40`–`0x7E` 和 `0x80`–`0xFE`，也就是说反斜杠 `0x5C`、大小写字母、大半个汉字区都在里面；落在范围外的（引号 `0x27`、点 `0x2E`、数字 `0x30`–`0x39`、空格 `0x20`）换成 `?`，一样是被吃掉。

四种后果，全都实测过：

| 源码 | 5.1 读到 | 那个字节的去向 |
| --- | --- | --- |
| `'D:\报告\2026'` | `D:\鎶ュ憡\2026` | 两个汉字，对齐，路径只是错的 |
| `'D:\新文件2026'` | `D:\鏂版枃浠?026` | 数字 `2` 被当成尾字节，年份少一位 |
| `'D:\新文件.csv'` | `D:\鏂版枃浠?csv` | 点被吃掉，`.csv` 变成 `csv` |
| `新建文件夹\out` | `鏂板缓鏂囦欢澶筡out` | `B9` 和反斜杠 `5C` 拼成一个字，两段路径并成一段 |
| `'中'` | `涓?` 且收尾引号不见了 | 引号被吃掉，字符串跨到下一行 |

前四行不报错。扩展名粘住、路径并段、年份少一位，脚本照跑，报错的是后面某一步「文件不存在」。第五行才报错，而报错信息里那一串 `鏂板缓…` 本身也是乱的，行号还指到下一行——因为解析器要一直找到下一个引号，才知道字符串在哪里结束。

一组文件里只要有一个字符串是奇数个汉字，整个文件后半截的引号配对就全错位，`PARSE_ERRORS` 会连着报好几条，指向的行号全不对。这时候别按行号找，先看文件里最靠前的那处中文。

## 到了运行时就只剩一个退出码

`Test-Path` 拿到的是错串，答案是 False：

```powershell
Test-Path 'E:\项目\Note'   # True
Test-Path 'E:\椤圭洰\Note'   # False
```

然后 `Get-ChildItem -LiteralPath` 打到一个不存在的路径上，属于非终止错误：脚本不会停，继续往下走，最后要么什么都不做，要么在某一处「顺手」写了个空文件。

调用方看到的是退出码。两条实测的路：

- 解析失败时，`powershell.exe` 把错误写进 stderr，进程返回 1。
- 命令能解析、最后一条命令失败时，也是 1。`powershell.exe -NoProfile -Command 'Get-ChildItem C:\nope; "done"'` 返回 0，把 `"done"` 去掉就返回 1——成败看的是最后一条。

计划任务、`Start-Process -Wait -PassThru` 这类调用方通常只读 ExitCode，不管 stderr 里写了什么。于是一个中文目录把它顶翻了，日志里那行是空的，只剩一个 1。我第一次撞上就是这样：一个提权脚本在 5.1 下退出码 1，什么都没打出来，换成 `pwsh` 跑同一份文件，一次过。

## 同一台机器，两代 PowerShell，四件事上的默认值全不一样

读脚本只是其中一格。四件事各测一遍，写出来的是实际落盘的字节：

| 动作 | Windows PowerShell 5.1 | PowerShell 7 | 字节 |
| --- | --- | --- | --- |
| 读无 BOM 的 `.ps1` | ANSI（GBK） | UTF-8 | — |
| `Get-Content` 读无 BOM 文本 | ANSI（GBK） | UTF-8 | — |
| `Out-File` / `>` | UTF-16LE 带 BOM | UTF-8 无 BOM | `FF FE` 对 `E4 B8 AD E6 96 87` |
| `Set-Content` 新建文件 | ANSI（GBK） | UTF-8 无 BOM | `D6 D0 CE C4` 对 `E4 B8 AD E6 96 87` |

同样写「中文」两个字，四种动作落盘是三种字节。

这些默认值凑在一起会互相绊：7 默认写无 BOM 的 UTF-8，5.1 读它就是乱码；5.1 的 `Out-File` 默认写 UTF-16LE，7 认得出 BOM、读得对，但那文件里每个 ASCII 字符后面跟一个 `0x00`，git 按二进制处理，diff 什么都没有；5.1 的 `Set-Content` 写 GBK，7 按 UTF-8 读，屏幕上是一串 `�`。

## chcp 65001 管不了它，BOM 可以

`chcp 65001` 改的是控制台的代码页，不是引擎读文件用的那个 ANSI 代码页。在 5.1 里切完再问一次：

```powershell
powershell.exe -NoProfile -Command 'chcp 65001 > $null; [Text.Encoding]::Default.WebName'
```

回的是 `gb2312`，`[Console]::OutputEncoding` 倒是变成了 `utf-8`。所以 `chcp` 能治屏幕上打出来的乱码，治不了脚本里的。

管用的是 BOM。同一份 `$Dir = 'E:\项目\Note'`，存成 UTF-8 带 BOM 再解析：`errors=0`，值是 `E:\项目\Note`。7 也认 BOM，两边都没有意见。

给一个已经写好的文件补 BOM：

```powershell
$f = 'D:\script\backup.ps1'
$text = [IO.File]::ReadAllText($f, [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($f, $text, [Text.UTF8Encoding]::new($true))
```

读的时候按 UTF-8 解码，写的时候换成 `new($true)`，文件头就多了 `EF BB BF` 三个字节。跑完再解析一次，5.1 读出来的就是 `E:\项目\Note`。这一步的前提是文件本来就是 UTF-8——本来是 GBK 的文件直接这么走，会被当成坏 UTF-8 读出 `?`，再写回去就真坏了，得先转码。

反过来的方向也得管：读别人给的文本文件，5.1 要写 `Get-Content -Encoding UTF8`，7 不用（它默认就是）。同一份数据文件，5.1 不加参数读出 `椤圭洰=Note`，加上参数就是 `项目=Note`。

系统级的办法是把 ANSI 代码页整个换成 65001（设置里那个 Beta 选项）。换了之后 5.1 确实读对，代价是这台机器上每一个按 ANSI 读文件的程序一起换码页——老软件的安装程序、部分 CAD 和财务软件都在这个名单里。为了几个脚本动全机的码页，不划算。

## 扫一遍自己的仓库

要动的文件是同一类：含非 ASCII 字节、又没有 BOM 的 `.ps1`。下面这份可直接存成 `scan-ps1-encoding.ps1`，脚本本身只用 ASCII 字符——它要是也带中文又没 BOM，第一个读坏它的就是 5.1。

```powershell
# List .ps1 files that PowerShell 5.1 reads with the wrong encoding.
# 5.1 decodes a BOM-less file as the ANSI code page; 7 as UTF-8.
# Usage: .\scan-ps1-encoding.ps1 -Path D:\script [-All]

param([string]$Path = '.', [switch]$All)

$n = 0; $bom = 0; $listed = @()
Get-ChildItem -LiteralPath $Path -Recurse -File -Filter *.ps1 -ErrorAction SilentlyContinue | ForEach-Object {
    $n++
    $b = [IO.File]::ReadAllBytes($_.FullName)
    $u8  = $b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF
    $u16 = $b.Length -ge 2 -and (($b[0] -eq 0xFF -and $b[1] -eq 0xFE) -or ($b[0] -eq 0xFE -and $b[1] -eq 0xFF))
    $kind = if ($u16) { 'utf16-BOM' } elseif ($u8) { 'utf8-BOM' } else { 'no-BOM' }
    if ($kind -ne 'no-BOM') { $bom++ }
    $nonAscii = $false
    for ($i = 0; $i -lt $b.Length; $i++) { if ($b[$i] -gt 0x7F) { $nonAscii = $true; break } }
    if ($nonAscii -and ($All -or $kind -eq 'no-BOM')) {
        $listed += '{0}  {1}' -f $kind, $_.FullName
    }
}
'{0} .ps1 scanned, {1} with a BOM, {2} listed' -f $n, $bom, $listed.Count
$listed
```

首行的三个数分别是扫了多少份、多少份带 BOM、多少份进了名单。名单只收该动的：纯 ASCII 不进，带 BOM 的也不进；加 `-All` 才把它们一起列出来，用来确认哪些已经处理过。名单是一次快照——新写一个 `.ps1` 不存 BOM，下一次它就在里面。

两条路，选一条走到底：

- 脚本要能被 5.1 执行，就存 UTF-8 带 BOM，并且别在 git 里把它改成无 BOM。
- 只给自己跑，就统一用 `pwsh`，在计划任务、快捷方式、`Start-Process` 里都写全路径 `C:\Program Files\PowerShell\7\pwsh.exe`，别用 `powershell`。

最怕的是第三种：写的时候用 7（无 BOM），跑的时候用 `powershell`（按 GBK），中间隔了一次提交、一次换机器，谁都不记得当初是怎么存的。

一份带中文的 `.ps1`，如果它必须在 `powershell.exe` 下跑，那它就得带 BOM；这是 5.1 唯一认的自我声明。
