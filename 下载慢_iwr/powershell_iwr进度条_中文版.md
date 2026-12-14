# 同一个 30 MB，PowerShell 5.1 的 Invoke-WebRequest 跑 12.9 秒：进度条吃掉的

同一个 30 MB 全零文件，同一个本地地址，差别只在写没写一行 `$ProgressPreference = 'SilentlyContinue'`。本机实测，Windows PowerShell 5.1 的 `Invoke-WebRequest` 开着默认进度条跑 12.9 秒，静默跑 0.1–0.2 秒；PowerShell 7.6 两样都是 0.1–0.2 秒。

| 跑法（同一个 30 MB 文件） | Windows PowerShell 5.1 | PowerShell 7.6 |
| --- | --- | --- |
| `Invoke-WebRequest` 默认 | 12.9 s | 0.1–0.2 s |
| `Invoke-WebRequest` + `SilentlyContinue` | 0.1–0.2 s | 0.1 s |
| `Net.WebClient.DownloadFile` | 0.1–0.2 s | 0.1 s |

修法就一行：`$ProgressPreference = 'SilentlyContinue'`。5.1 默认那格是 9 次测量的中位数，单看在 10.0–15.3 秒之间；其余各格都在 0.2 秒以内。每轮下载的三份文件 SHA256 一致——时间差与下载到的内容无关。机器是 Windows 11 26H2（build 26300.10251），5.1.26100.10248 与 pwsh 7.6.11；下载源是 127.0.0.1 上的 `python -m http.server`，全离线，与带宽无关。

## 复现不要网

先在一个窗口里造文件、起服务：

```powershell
python -c "import os; d=os.path.join(os.environ['TEMP'],'yan-big-20261214'); os.makedirs(d,exist_ok=True); open(os.path.join(d,'big.bin'),'wb').write(b'\0'*30000000); open(os.path.join(d,'big60.bin'),'wb').write(b'\0'*60000000)"
python -m http.server 8791 --bind 127.0.0.1 --directory "$env:TEMP\yan-big-20261214"
```

再在 5.1 与 7 里各跑一次探针。本目录的 [probe-iwr.ps1](probe-iwr.ps1) 只用 ASCII 字符，5.1 不会把它读坏：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-iwr.ps1 -Tag 51
pwsh -NoProfile -File probe-iwr.ps1 -Tag 7
```

探针只干三件事：给三种跑法各计一次时（墙钟时间与本进程的 CPU 时间，取的是 `Get-Process` 前后两次 `TotalProcessorTime` 的差）、比三份文件的 SHA256（纯 .NET 算的，不依赖模块自动加载）、删掉自己的临时目录。`-Tag` 决定临时目录的名字，每轮换一个，新旧结果不会互相覆盖。输出的前两行是壳的版本与默认的 `ProgressPreference`——两个壳里它都是 `Continue`，这一行就是全文的开关。5.1 量出来是这样（9 次里的其中一次）：

```
Shell: 5.1.26100.10248 (Desktop)
ProgressPreference(default): Continue
Url: http://127.0.0.1:8791/big.bin
IWR default progress: 12.9 s wall, 5.6 s cpu
IWR Silent: 0.1 s wall, 0.0 s cpu
WebClient.DownloadFile: 0.1 s wall, 0.1 s cpu
sizes: 30000000, 30000000, 30000000
all hashes equal: True
```

7 里同一个脚本：

```
Shell: 7.6.11 (Core)
ProgressPreference(default): Continue
Url: http://127.0.0.1:8791/big.bin
IWR default progress: 0.1 s wall, 0.1 s cpu
IWR Silent: 0.1 s wall, 0.0 s cpu
WebClient.DownloadFile: 0.1 s wall, 0.0 s cpu
sizes: 30000000, 30000000, 30000000
all hashes equal: True
```

在真实控制台窗口里跑（不是管道重定向），进度条照常画在窗口里，5.1 默认跑出 11.7 秒，与上面的数字同量级——慢不是测量方式带来的。你机器上的数字不会正好是这些，CPU、控制台、后台负载都会影响墙钟；但默认与静默之间的量级差不会变，几十倍到一百多倍。

默认与静默两次跑之间只隔那一行，地址、文件、网络路径一字不差。多出来的十几秒，只能出在进度渲染这一步。

## 时间花在渲染上，不在网络上

![同一个 30 MB 文件四种跑法的墙钟秒数：5.1 默认 12.9 秒，5.1 静默与 WebClient 各 0.1 秒，7 默认 0.2 秒](assets/fig1_timing.png)

CPU 的数字指向同一处。默认跑法里 powershell 进程自己烧掉 4.4–7.2 秒 CPU（中位数 5.6 秒），静默与 WebClient 都不超过 0.1 秒——网络路径在这台机器上只用得了 0.1 秒，多出来的十几秒不是在等数据。墙钟比进程 CPU 长出的那几秒也在这条渲染路径上：控制台侧的刷新不记进 powershell 的账，具体怎么分没有单独量，但静默跑 0.1 秒已经把网络这条嫌疑排掉了。

把文件换成 60 MB 再跑一遍（`big60.bin` 在上面那条造文件命令里一起生成了）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-iwr.ps1 -Tag 51-60mb -Url http://127.0.0.1:8791/big60.bin
```

```
Shell: 5.1.26100.10248 (Desktop)
ProgressPreference(default): Continue
Url: http://127.0.0.1:8791/big60.bin
IWR default progress: 26.3 s wall, 12.2 s cpu
IWR Silent: 0.2 s wall, 0.1 s cpu
WebClient.DownloadFile: 0.2 s wall, 0.0 s cpu
sizes: 60000000, 60000000, 60000000
all hashes equal: True
```

文件翻一倍，时间也大约翻一倍：26.3 秒是 30 MB 中位数的 2.0 倍，CPU 12.2 秒是中位数的 2.2 倍。**时间随字节量线性增长，说明成本按读到的每个字节付，不是按下载次数付**。进度刷新跟着字节走：读到一块，记一条，屏幕跟着一块。下载本来 0.1 秒就能走完，刷新把这条路拖成了十几秒。

这不是新问题，上游早把原因定了下来。2016 年 PowerShell/PowerShell[#2138](https://github.com/PowerShell/PowerShell/issues/2138) 报「进度条会显著拖累 cmdlet 性能」；PSCore 6 的修法在 [#2822](https://github.com/PowerShell/PowerShell/pull/2822)：进度面板改到单线程上、最多每 200 毫秒刷新一次，不再逐条记录渲染。这个 PR 的作者附了自己的测量：一万次 `Write-Progress` 调用，改前 30.7 秒，改后 1.03 秒——渲染进度记录本身就是按秒计价的开销。2017 年的 [#5284](https://github.com/PowerShell/PowerShell/issues/5284) 里微软成员 Steve Lee 把两代差别说明白了：Windows PowerShell 的进度条几乎一直在更新（原话 "pretty much all the time"），对任何更新进度的 cmdlet 影响都大；PSCore 6 用定时器把刷新压到每 200 毫秒一次，「让 CPU 多待在命令里，少花在刷屏幕上」。从 PowerShell 6 起进度条照更，只是节流了——7 里默认与静默一样快，就是这件事的样子。

## 5.1 里的 curl 走的是同一条路

5.1 里 `curl` 是 `Invoke-WebRequest` 的别名——名字怎么解析的，上一篇[《`curl -sS` 在 PowerShell 5.1 报参数错误》](../别名遮蔽_powershell/powershell_curl别名_中文版.md)写过。这篇是它在性能上的后果：5.1 里 `curl <url>` 走的是同一条下载路径，30 MB 一样 12.9 秒；按这条线性关系外推，100 MB 的文件要 43 秒上下（外推值，没实测）。7 里两个维度都换了：`curl` 解析到 `curl.exe`，不再经过 `Invoke-WebRequest`；就算在 7 里显式写 `Invoke-WebRequest`，进度刷新早已节流，也快。

真正中招的多半是把 IWR 写对的人：别名那档子事至少在报错里看得见，慢却不留痕迹——命令成功，文件完好，就是慢。脚本里下载文件的场景多半是 `Invoke-WebRequest -OutFile`，CI 里拉安装包、拉依赖也常是它。2022 年的 [#16914](https://github.com/PowerShell/PowerShell/issues/16914) 里有人报：同一个 70 MB 文件，5.1 的 `Invoke-WebRequest` 跑 154.4 秒，`Net.WebClient` 跑 3.41 秒，差了 45 倍。合作者的答复是：这是 5.1 用进度流方式的已知问题，`$ProgressPreference = 'SilentlyContinue'` 可以绕开，PowerShell 7+ 已修复。这个行为到今天的 5.1.26100.10248 还在：本文的全部数字就量自这个版本。

## 绕开的三条路，怎么选

- `$ProgressPreference = 'SilentlyContinue'`——一行，`Invoke-WebRequest` 的对象返回还在，`StatusCode`、`Content`、`Headers` 都取得到。代价是这个会话里所有进度记录都安静，不只是这一次下载；想再看进度，用完改回来。这个变量跟着 PowerShell 的作用域走：写在脚本开头，只影响这个脚本和它调用的子作用域；设在会话里，后面所有命令一起安静。
- `curl.exe`——本机 8.23.0，实测下载同一个文件 0.2 秒墙钟、0.0 秒 CPU（`Measure-Command { curl.exe -sS -o big.bin http://127.0.0.1:8791/big.bin }`），哈希与源一致。5.1 里写 `curl.exe` 才真的是 curl，写 `curl` 落到的还是别名。
- `Net.WebClient.DownloadFile`——实测 0.1–0.2 秒，三者里最稳；但它只给文件，不给响应对象，要查状态码、读响应头就用不上它。WebClient 是老 API，微软后来主推 HttpClient；不过只干「把文件放到磁盘上」这一件事，它仍是三者里最省事的。

`Start-BitsTransfer` 也是常见的下载选择，这篇没有测它。

交互窗口里，进度条是画给人看的；脚本里，没人看屏幕。5.1 的 `Invoke-WebRequest` 把进度条当成默认开着的功能，**而它是按字节收的税——文件越大税越重，与网速无关**。不需要给人看进度的脚本不该交这笔税：一行 `SilentlyContinue`，12.9 秒回到 0.1 秒。
