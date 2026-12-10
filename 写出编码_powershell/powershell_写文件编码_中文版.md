# PowerShell 5.1 的三套默认编码：`Out-File` 写 UTF-16，`Set-Content` 写 GBK，`Export-Csv` 写 ASCII

同一行 `"中文"`，在 Windows PowerShell 5.1 里有三种落盘结果：`"中文" > out.txt` 得到 `ff fe` 开头的 UTF-16LE，`Set-Content out.txt "中文"` 得到 `d6 d0 ce c4` 的 GBK，`Export-Csv` 干脆把中文写成两个问号 `3f 3f`。

这三条命令在 PowerShell 7 里都是 UTF-8 无 BOM。下游换成 Python，前两种在 `json.load` 上抛 `UnicodeDecodeError`，卡在 `0xff` 与 `0xd6`；第三种不抛错，数据直接没了。

我把这几条写法在两版 PowerShell 里各跑了一遍：`ConvertTo-Json | Out-File` 写出的 `config.json` 是 UTF-16，Python 读第一行就报 `invalid start byte`；换成 `| Set-Content` 是 GBK，报错变成 `0xd6`。两个命令，两种坏法。

## 一条 `中文`，五种写法

把这几种写法在两版 PowerShell 里各跑一遍，读文件头：

| 写法 | 5.1 字节 | 5.1 编码 | 7 字节 | 7 编码 |
| --- | --- | --- | --- | --- |
| `"中文" > out.txt` | `ff fe 2d 4e 87 65` | UTF-16LE + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `"中文" \| Out-File out.txt` | `ff fe 2d 4e 87 65` | UTF-16LE + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `Set-Content out.txt "中文"` | `d6 d0 ce c4` | GBK（ACP 936） | `e4 b8 ad e6 96 87` | UTF-8 |
| `Out-File -Encoding utf8` | `ef bb bf e4 b8 ad` | UTF-8 + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `[IO.File]::WriteAllText` | `e4 b8 ad e6 96 87` | UTF-8 | `e4 b8 ad e6 96 87` | UTF-8 |

`>` 和 `Out-File` 在 5.1 里是同一件事：重定向就是 [Out-File](https://learn.microsoft.com/powershell/module/microsoft.powershell.utility/out-file) 的语法糖，默认编码是 `Unicode`，也就是 UTF-16LE 带 BOM。UTF-8 那一行之所以带 BOM，是因为 5.1 的 `-Encoding utf8` 指的就是「UTF-8 带 BOM」，没有别的选择；[about_Character_Encoding](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_character_encoding) 里写着，Windows PowerShell 的任何 Unicode 编码都带 BOM，6 以上默认 `utf8NoBOM`。

`Set-Content` 走的是另一本账：默认 `Default`，落到系统 ANSI 代码页。`Get-Content` 和它是一对，默认也是 `Default`——先看 BOM，没有 BOM 就按 ANSI 解。这台机器是 936，所以 `中` 写成 `d6 d0`、`文` 写成 `ce c4`。换成 1252 的机器，同一个字符串交给那个编码器是 `3f 3f`——两个问号，`Set-Content` 不报错，只是写不了。

## `Export-Csv` 的 ASCII 不是编码，是丢字

`Export-Csv` 在 5.1 的默认编码是 `ASCII`。ASCII 只有 128 个字符，中文一个都放不进去。`@([pscustomobject]@{ name = "中文" }) | Export-Csv out.csv` 写出的文件是 14 字节：

```text
"name"\r\n"??"\r\n
```

两个问号对应两个汉字，字节 `3f 3f`。这不是「编码没对上、转一下就好」，是写的时候就替换掉了，原文件里再也找不回中文。7 的同一行是 18 字节，`"中文"` 原样在。

`ConvertTo-Json` 更能说明问题：它只负责把对象变成字符串，落盘编码由管道后面那件命令决定。同一份 JSON 交给 `Set-Content` 得到 GBK 的 27 字节，交给 `Out-File` 得到 UTF-16LE 的 52 字节。文件名一样、内容一样，字节数差了近一倍。

## 7 把默认改成了 UTF-8 无 BOM

PowerShell 7 把上面几件的默认值统一成了 `utf8NoBOM`，`-Encoding utf8` 也不再带 BOM。要 BOM 得显式写 `utf8BOM`，而这个值在 5.1 里不存在——5.1 的可选集只有 `unknown,string,unicode,bigendianunicode,utf8,utf7,utf32,ascii,default,oem`，写 `utf8BOM` 会被参数校验直接挡回。

这不是「7 更对」，是两边不一致。同一份 `.ps1` 脚本在两版下跑，写出的文件字节不同；一个只在 5.1 上维护的脚本，迁移到 7 之后，原本靠 BOM 识别的下游（旧版 Excel、某些 Windows 工具）会开始把 UTF-8 当 ANSI 读。

要确认手上这一版用哪套默认，跑一句 `$PSVersionTable.PSVersion.Major`：6 及以上是 UTF-8 无 BOM，5.1 不是。机器上新旧两个 shell 并存时，先分清这一句再动手，比事后拿十六进制猜便宜。

## 代码页、文件、管道，三本账

第一反应往往是 `chcp 65001`。在这台机器上，5.1 先 `chcp 65001` 再 `Set-Content`，写出的还是 `d6 d0 ce c4` 的 GBK，6 个字节。`chcp` 改的是控制台的输入输出代码页，`Set-Content` 用的是 .NET 的 `Encoding.Default`，也就是系统的 ANSI 代码页，两者不是同一个开关。

`$OutputEncoding` 又是第三本账：它管的是 PowerShell 把字符串交给外部程序时用什么编码。5.1 的默认值是 `us-ascii`：

```text
$OutputEncoding = us-ascii
"中文" | python -c "import sys; d=sys.stdin.buffer.read(); print(len(d), d.hex())"
-> 4 3f3f0d0a
```

Python 收到的是两个问号。7 的 `$OutputEncoding` 是 UTF-8，同一条管道收到 `e4b8ade69687`。三本账各管一段，改一处不动另外两处。

## 同族的两个写者

`Export-Clixml` 也分版本：5.1 写出 UTF-16LE 带 BOM（`ff fe` 开头，566 字节），7 写出 UTF-8（286 字节）。同一个对象、同一棵树，文件差近一倍。

`Start-Transcript` 反过来：5.1 的日志是 UTF-8 带 BOM（`ef bb bf` 开头），7 的不带 BOM。同一个命令、同一段输出，前三个字节不同。

## 下游读到的四种结果

把上面写出的文件交给 Python：

```text
data.json         utf-8   FAIL UnicodeDecodeError: 'utf-8' codec can't decode byte 0xd6 in position 17
data-outfile.json utf-8   FAIL UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0
export.csv        utf-8   OK text='"name"\r\n"??"\r\n'
append.txt        utf-8   '\ufeff中文\r\n中文\r\n'
```

`utf-8` 与 `utf-8-sig` 都读不了前两个：`utf-8-sig` 只去掉开头的 BOM，管不了 UTF-16，也管不了 GBK。`json.load` 用 `utf-16` 去读 GBK 的文件，报的是 `truncated data`——它能读出的字符数对不上。

第三行不报错。CSV 里的中文已经变成 `??`，读进来就是两个问号，校验也查不出来。

Markdown 更隐蔽。带 BOM 的 `# Title` 在 Python-Markdown 里渲染成 `<p>\ufeff# Title</p>`，标题不是标题，是一段以不可见字符开头的正文。TOML 也一样，`tomllib.loads('\ufeffa = 1')` 报 `Invalid statement (at line 1, column 1)`。这两个格式都要求文件从第一个字节开始就是内容，BOM 不是内容。

Git 对 UTF-16 的处理是把它当二进制：`git diff --stat` 显示 `log.txt | Bin 10 -> 12 bytes`，行数、内容全看不见。UTF-8 无 BOM 的那份才有 `1 +` 这样的行级差异。

## 追加会把两种编码缝在同一个文件里

比写错更麻烦的是追加。5.1 的 `Add-Content` 默认还是 ANSI，`>>` 默认还是 UTF-16，但它们只看目标文件有没有 BOM：有就沿用，没有就按自己的默认写。

先写一行 UTF-8 无 BOM，再用 `Add-Content` 追加一行：

```text
e4 b8 ad e6 96 87 0d 0a  d6 d0 ce c4 0d 0a
```

前 8 字节是 UTF-8 的「中文」，后 6 字节是 GBK 的「中文」。文件从此既不是 UTF-8 也不是 GBK。5.1 的 `Get-Content` 按 GBK 读，前一行成了 `涓`、一个私用区字符和 `枃`，后一行「中文」倒是对的；7 的 `Get-Content` 按 UTF-8 读，前一行对，后一行是四个 `�`；两边都不抛错。会抛错的是严格解码器：Python 按 UTF-8 在第 8 字节的 `d6` 断，按 GBK 在第 2 字节的 `ad` 断。UTF-16 读整份也不报错，只把前一行读成乱字。错在哪一字节，取决于拿哪个解码器来读。

`>>` 更直接。先写一行 UTF-8 无 BOM，再 `>>` 一行：

```text
e4 b8 ad e6 96 87 0d 0a  2d 4e 87 65 0d 00 0a 00
```

后半段 `2d 4e 87 65` 是 UTF-16LE 的「中文」，`0d 00 0a 00` 是它的换行。前半段还是 UTF-8。同一个文件里，两行用两套编码。

7 的 `>>` 反过来：追加到 5.1 留下的 UTF-16 日志时，它读出全文、按 UTF-8 写回。文件从 10 字节变成 16 字节，每一行都变了。如果这份日志在 Git 里，这一笔追加就是整文件重写。

## 把编码写全

这几种写法里，只有 `[IO.File]::WriteAllText` 在两版下行为一致：UTF-8、无 BOM、不加换行。要在 5.1 里得到同样的结果，也可以 `Set-Content` 之后去掉 BOM，或者直接用 .NET：

```powershell
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText($path, $text, $utf8)
```

要 BOM 就反过来，`[Text.UTF8Encoding]::new($true)`；7 里也可以 `-Encoding utf8BOM`。

读的时候别信默认：5.1 的 `Get-Content` 对无 BOM 的 UTF-8 按 ANSI 解，`中文` 读成三个乱码字符；7 的 `Get-Content` 对 GBK 按 UTF-8 解，每个字节变成一个 `U+FFFD`。同一份文件，两版读出两种错法。

读回来同样要把编码写上。5.1 里 `Get-Content -Encoding utf8` 读得了无 BOM 的 UTF-8，不写就按 ANSI 解。7 读 5.1 留下的 GBK 要给编码名：`-Encoding 936` 在 7 里认，在 5.1 里不认——5.1 的可选集只有 `Default`、`Oem`、`Unicode` 这些名字，没有数字，也没有 `ansi`。

`Export-Csv` 在 5.1 里必须显式写 `-Encoding UTF8`，否则中文直接变问号；`ConvertTo-Json` 落盘前想清楚是谁在写它。

## 自查：看前四个字节

不用记哪条命令是什么默认值，写一个文件，读它的头：

```powershell
$p = Join-Path $env:TEMP 'enc.txt'
'中文' | Out-File $p
$b = [IO.File]::ReadAllBytes($p)[0..3]
($b | ForEach-Object { $_.ToString('x2') }) -join ' '
```

`ff fe` 是 UTF-16LE，`ef bb bf` 是 UTF-8 带 BOM，`e4 b8 ad` 是 UTF-8 的「中」，`d6 d0` 是 GBK。四个字节足够判断这份文件是谁写的、下游该按什么读。

前两个字节就是写者的签名：`ff fe` 是 5.1 的重定向，`ef bb bf` 是带 BOM 的 UTF-8，而 GBK 什么都没有——没有 BOM 的那一种，正是最难认的。
