# 原生命令输出的 UTF-8 中文，PowerShell 5.1 和 7 都读成乱码：chcp 65001 不管用

在真实终端里让 python 把「中文输出测试」的 18 个 UTF-8 字节原样打出来，PowerShell 捕获到的是这 9 个字符（实测，Windows PowerShell 5.1 与 PowerShell 7 输出相同）：

```
U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
```

其中一个 U+E15F 在私用区，屏幕上可能只是一个空框。`git log` 的中文提交信息同样中招——实测「中文提交」的 12 个 UTF-8 字节出来是 6 个字符：`U+6D93 U+E15F U+6783 U+93BB U+612A U+6C26`。

答案一句话：PowerShell 用 `[Console]::OutputEncoding` 把原生命令输出的字节解码成字符串，中文系统上这个值默认是 `gb2312`——UTF-8 的字节被按 GBK 解，自然是乱码。修法也是一行：`[Console]::OutputEncoding = [Text.Encoding]::UTF8`。反直觉的是 `chcp 65001`：它改不动这个值，实测在下面「chcp 65001」一节。

机器是 Windows 11 26H2（build 26300.10251），`powershell` 5.1.26100.10248、`pwsh` 7.6.11、git 2.55.0.windows.3、python 3.12.14，控制台代码页 936。文中所有数字出自本目录的探针脚本 [probe-codepage.ps1](probe-codepage.ps1)：纯 ASCII，两壳可跑，`-Mode` 选场景，`-Tag` 区分输出文件。

## 复现要在真实终端里

这事必须在真实终端窗口里跑。重定向的会话（CI、管道捕获输出）里 `[Console]::OutputEncoding` 恒为 `utf-8`，乱码复现不出来——这也是「为什么有人在某些机器上没事」的答案之一，见文末「为什么有人在某些机器上没事」。

自己的终端里两条命令就够：

```powershell
[Console]::OutputEncoding.WebName
# gb2312
python -c "import sys;sys.stdout.buffer.write(bytes.fromhex('e4b8ade69687e8be93e587bae6b58be8af95'))"
# 屏幕上出来的是文首那 9 个乱码字符
```

第一条读的是这个窗口在用的解码器；第二条让 python 绕过一切文本层，直接把「中文输出测试」的 18 个 UTF-8 字节写出去。读出来若不是 `gb2312`，你的机器已经在下面「为什么有人在某些机器上没事」的某一种「没事」状态里。要看码点，捕获进变量再展开：

```powershell
$x = python -c "import sys;sys.stdout.buffer.write(bytes.fromhex('e4b8ade69687e8be93e587bae6b58be8af95'))"
([int[]][char[]]$x | ForEach-Object { 'U+{0:X4}' -f $_ }) -join ' '
```

用 git 的话还有更日常的复现：任何已经有中文提交信息的仓库里直接 `git log --oneline`，message 那一段就是乱码。「回到 git」一节有实测的码点。

想一次看全，就在自己终端里跑探针（子进程继承这个真实控制台）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-codepage.ps1 -Mode base -Tag me
Get-Content (Join-Path $env:TEMP 'yan-cpg-me.txt')
```

## 解码跟着一个值走

乱码发生在哪？不在屏幕上，也不在 git 里。PowerShell 接收原生命令输出的完整路径：命令把字节写进管道，PowerShell 读管道、按 `[Console]::OutputEncoding` 把字节解码成字符串，字符串再去变量、去屏幕。乱码出在解码这一步，到屏幕时已经定了。

探针的默认状态输出（模式 `base`；5.1 与 7 除 Shell 一行外逐项相同）：

```
Mode: base
Shell: 5.1.26100.10248
Console.OutputEncoding: gb2312
chcp: 活动代码页: 936
utf8-bytes codepoints: U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
utf8-bytes equals expected: False
gbk-bytes codepoints: U+4E2D U+6587
gbk-bytes equals expected: True
```

探针让 python 打两种字节：前一种是文首那 18 字节的 UTF-8，后一种是 `d6 d0 ce c4`——GBK 编码的「中文」四字节。结果把话说全了：UTF-8 解成 9 个乱码字符，GBK 解得干干净净，是 `U+4E2D U+6587`。18 字节出来 9 个字符，是因为 GBK 按双字节走：18 字节正好凑成 9 对，一对出一个字，没有落单的字节。

所以这不是「PowerShell 读不懂中文」，是解码器认的是 GBK：给它 GBK 就读得对，给它 UTF-8 就读出乱码。凡是输出 UTF-8 字节的原生命令都走这条路；两壳行为完全一致，PS7 也没有自动修好这个方向。

## chcp 65001：控制台变了，这个值没变

第一反应永远是 `chcp 65001`。探针实测（模式 `chcp`：先跑 chcp 65001，再第一次读 `[Console]::OutputEncoding`）：

```
chcp before: 活动代码页: 936
chcp after: Active code page: 65001
Console.OutputEncoding after chcp: gb2312
utf8-bytes-after-chcp codepoints: U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
utf8-bytes-after-chcp equals expected: False
```

控制台代码页确实变了——chcp 自己的复读是 65001——但 `[Console]::OutputEncoding` 仍是 `gb2312`，解出来的乱码字符与改前逐字相同。探针在 chcp 之后才第一次读它，读到的还是旧值。

控制台这边其实有两个代码页：输入码页和输出码页，用 kernel32 的两个函数直读（探针的模式 `cp` 就是它）：

```powershell
Add-Type -Name K32 -Namespace W -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint GetConsoleCP(); [DllImport("kernel32.dll")] public static extern uint GetConsoleOutputCP();'
[W.K32]::GetConsoleCP(); [W.K32]::GetConsoleOutputCP()
```

探针在每一步各拍一次快照（两壳相同）：

| 时点 | GetConsoleCP（输入） | GetConsoleOutputCP（输出） | [Console]::OutputEncoding |
| --- | --- | --- | --- |
| 控制台默认 | 936 | 936 | gb2312 |
| `chcp 65001` 之后 | 65001 | 65001 | gb2312 |
| `chcp 936` 改回之后 | 936 | 936 | gb2312 |
| setter 之后（下一节） | 936 | 65001 | utf-8 |

chcp 把两个码页都动了，就是不碰 .NET 读的那个值；setter 把 .NET 读的值动了，顺带把输出码页带到 65001，输入码页留在 936。这里还藏着一个坑：chcp 的复读不代表输出码页——setter 之后 chcp 仍报 936，它跟 GetConsoleCP 一致，输出码页那时已经是 65001。看输出码页要用 GetConsoleOutputCP，别拿 chcp 的复读当它的证人。

## 修法就是一行

setter 的实测输出（模式 `setenc`；两壳相同）：

```
Console.OutputEncoding after setter: utf-8
chcp after setter: Active code page: 936
utf8-bytes-after-setter codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes-after-setter equals expected: True
gbk-bytes-after-setter codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes-after-setter equals expected: False
```

UTF-8 字节立即解对了：`U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5`，就是「中文输出测试」。但注意最后两行：原来解得对的 GBK 四字节，现在解成了 3 个 `U+FFFD`。**这个值只站一边**——默认控制台站 GBK 那边，setter 站 UTF-8 这边：设完之后，输出 UTF-8 的工具正常了，输出 GBK 的工具反过来乱。git 输出 UTF-8（实测，见「回到 git」）；具体某个工具吐的是 UTF-8 还是 GBK，捕获一次看码点就知道。

setter 的作用域是当前进程：只在当前窗口生效，关窗即失效，新窗口重新按控制台默认初始化（码页 936 的窗口，默认就是 `gb2312`）。想让它常驻，写进配置文件：`$PROFILE` 有四个路径（AllUsersAllHosts、AllUsersCurrentHost、CurrentUserAllHosts、CurrentUserCurrentHost），把这一行写进 `$PROFILE.CurrentUserAllHosts`，当前用户以后每个新窗口都带着这个值开机。写之前先想清楚接不接受上段的取舍——同一个窗口里还要调输出 GBK 的工具，设完之后它们反而出乱码。

## 回到 git

探针的模式 `git`：建一个临时仓库，提交一条中文 message（探针是纯 ASCII 的，message「中文提交」由码点构造），捕获 `git log --oneline`，跑 setter 再捕获一次（两壳相同）：

```
git message part codepoints (before fix): U+6D93 U+E15F U+6783 U+93BB U+612A U+6C26
git message part equals (before fix): False
git message part codepoints (after setter): U+4E2D U+6587 U+63D0 U+4EA4
git message part equals (after setter): True
```

修复前 message 部分是 6 个乱码字符——「中文提交」的 12 个 UTF-8 字节按 GBK 两两成对解出来的；setter 之后就是原本的 `U+4E2D U+6587 U+63D0 U+4EA4`。git 输出的是 UTF-8 字节：同一份输出，按 UTF-8 解码就还原出原文。临时仓库由探针用完即删。

## 为什么有人在某些机器上没事

同一个脚本，在终端里乱码，在 CI 里却没事。实测至少两条路通向「没事」，这两条路上 `[Console]::OutputEncoding` 一开始就是 `utf-8`。

第一条，PowerShell 启动时控制台已经是 65001。先在 cmd 里跑 `chcp 65001` 再启动 powershell，探针 `base` 模式的输出（两壳相同）：

```
Console.OutputEncoding: utf-8
chcp: Active code page: 65001
utf8-bytes codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes equals expected: True
gbk-bytes codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes equals expected: False
```

值一出生就是 utf-8，UTF-8 输出自然是对的——代价也如上一节所见：GBK 输出解成 `U+FFFD`。

第二条，会话里根本没有控制台。输出被重定向到管道时，`[Console]::OutputEncoding` 恒为 `utf-8`。同一份探针脚本直接跑（继承管道）与用 `Start-Process` 造真实控制台跑，是两组结果；前者的输出：

```
Console.OutputEncoding: utf-8
chcp: Active code page: 936
utf8-bytes codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes equals expected: True
gbk-bytes codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes equals expected: False
```

同一份脚本、同一个 python，差别只在会话有没有控制台：有控制台是 `gb2312`，乱码；没有是 `utf-8`，正确。CI 这类用管道捕获输出的场景走的就是后一条路——所以同一个脚本在终端里乱码、在 CI 里没事，不是机器不同，是会话不同。

四种会话，一张表（全部实测，两壳相同）：

| 会话 | [Console]::OutputEncoding | UTF-8 输出 | GBK 输出 |
| --- | --- | --- | --- |
| 真实控制台，码页 936（默认） | gb2312 | 乱码 | 正确 |
| 启动前控制台已是 65001 | utf-8 | 正确 | 3 × U+FFFD |
| 重定向会话（管道捕获） | utf-8 | 正确 | 3 × U+FFFD |
| 当前窗口跑过 setter | utf-8 | 正确 | 3 × U+FFFD |

反方向是另一本账：PowerShell 把字符串交给原生命令时用什么编码，由 `$OutputEncoding` 决定——5.1 默认 us-ascii，7 默认 utf-8，两者的差别与后果在[《PowerShell 5.1 的三套默认编码》](../写出编码_powershell/powershell_写文件编码_中文版.md)里，那是同一条路的另一半。

判据一句话：**在真实终端里读 `[Console]::OutputEncoding.WebName`，读到什么，解码就按什么**。读到 `gb2312`，UTF-8 输出必然乱码，chcp 改不动它；想让它按 UTF-8 解，就自己把这个值设成 UTF8——一行，当前窗口生效。