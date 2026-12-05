# 所有终端变回 conhost 黑框：`wt.exe` 别名没了，`%%Startup` 里两个 GUID 也没了

某天开始，新开的控制台窗口全是黑框。Win+R 敲 `cmd`、在资源管理器里开终端、在编辑器里点终端，落下来的都是 conhost。`wt` 也敲不出来，报的是「不是内部或外部命令」。

没有报错，没有弹窗，只是回到 Windows 10 之前的样子。

Windows 11 22H2 起，控制台的默认宿主已经换成 Windows Terminal（[微软的支持页](https://support.microsoft.com/en-us/windows/apps/command-prompt-and-windows-powershell)）。也就是说黑框不是默认状态，是回落状态。

## 先分清眼前这个黑框是谁

conhost 不是「旧版终端」那么简单，它是系统里的兜底宿主，每次创建没有控制台的进程，都由 `kernelbase.dll` 顺手拉起一个接住。看见黑框不等于 conhost 坏了，只等于委派没有交出去。

两条判据：

```text
$env:WT_SESSION    -> 这个进程是不是从 WT 的某个标签里起来的
窗口类名            -> CASCADIA_HOSTING_WINDOW_CLASS 还是 ConsoleWindowClass
```

`WT_SESSION` 是 Windows Terminal 给子进程注入的环境变量，在纯 conhost 窗口里是空的。它只说明「这个进程从 WT 里起来」，不说明 WT 是系统默认终端，两件事要分开看。

窗口类名要 P/Invoke 一次才拿得到，嫌麻烦就直接看任务管理器：委派成功时，`WindowsTerminal.exe` 下面挂着 `OpenConsole.exe`，再下面是客户端。

别再拿「`cmd.exe` 的父进程是不是 conhost」去判。conhost 是旁挂起来的，和客户端不是父子关系，实测里 `cmd.exe` 的父进程是发起它的那个 shell。

## 默认终端是两级委派，不是换一个 exe

微软终端仓库的 [spec #492](https://github.com/microsoft/terminal/blob/main/doc/specs/%23492%20-%20Default%20Terminal/spec.md) 把这件事拆成三个进程：

- inbox console：`C:\Windows\System32\conhost.exe`，系统自带，永远在；
- updated console：`OpenConsole.exe`，随 Windows Terminal 包一起发；
- terminal UX：`WindowsTerminal.exe`，真正的界面。

创建控制台的流程是：进程没有控制台 → `kernelbase.dll` 起一个 conhost → conhost 看连接包里要不要建窗口 → 要建，就查有没有登记「替身控制台」，有就交出去 → 替身控制台再查有没有登记「终端应用」，有就再交一次。交完之后，界面由 Windows Terminal 画，ConPTY 在底下接。

![默认终端的两级交接：conhost 查 DelegationConsole 交给替身控制台，OpenConsole 再查 DelegationTerminal 交给终端界面；任一级不成立就停在那一级，窗口还是黑框](assets/fig1_delegation.png)

交出去的那个 conhost 并不退出。spec 里专门写了原因：Ctrl+C 这类信号要靠它转给客户端，操作系统只认最初附着的那一个。所以它留在进程树里，是这条链最底下的一环。

spec 里还有一句，解释了为什么整个过程一声不吭：

> If any portion of the delegation fails, we will progressively degrade back to a `conhost` style Win32+GDI UX and nothing will be different from before.

任何一段失败，都逐级回落到 conhost，和以前没有区别。没有日志，也没有事件，事件查看器里不会留痕——它本来就把「回落」当成正常路径。

## `%%Startup` 这个名字不是乱起的

委派登记写在 `HKCU\Console\%%Startup` 下，两个 `REG_SZ`：

```text
DelegationConsole    {2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}
DelegationTerminal   {E12CFF52-A866-4C77-9A90-F570A7AA2C6B}
```

值是 COM 类的 CLSID，不是 exe 路径。spec 里写了为什么用 COM：包里登记的应用、传统应用、WinRT 库都能登记 COM 服务，而 conhost 在包外，只能按 CLSID 去类根里找。

`%%` 也有解释。`HKCU\Console` 下的子键传统上是按客户端路径命名的，比如这台机器上有 `%SystemRoot%_System32_WindowsPowerShell_v1.0_powershell.exe`，一个 exe 一份控制台偏好。`%%` 永远不会解析成一个合法路径，正好用来放这两个不属于任何一个 exe 的值。

spec 里还留了一句：单开这个子键，是预备将来给这两个值加 ACL 保护。脚本里改不动它的时候，先看权限。

这两个 GUID 不用背，也不能手抄错一位。它们就写在 Windows Terminal 包自己的 `AppxManifest.xml` 里，是 `<com:Class Id="...">` 的两条。

`OpenConsole.exe` 和 `WindowsTerminal.exe` 同在一个包里，版本一起走，升级 WT 时替身控制台也跟着换。

## 三处一起查

委派要靠三样东西同时成立，坏一样就是黑框：

| 部位 | 查法 | 正常的样子 |
| --- | --- | --- |
| 包注册 | `Get-AppxPackage -Name *WindowsTerminal*` | `Status = Ok`，`SignatureKind = Store` |
| 执行别名 | `$env:LOCALAPPDATA\Microsoft\WindowsApps\wt.exe` | 存在，0 字节，属性含 `ReparsePoint` |
| 委派登记 | `HKCU\Console\%%Startup` 两个值 | 两个 GUID 都在 |

别名那个 0 字节会让第一次看的人以为文件坏了。AppExecutionAlias 本来就是 0 字节的 reparse point，指向包里的真 exe；它坏掉的样子不是变小，是消失。

这台机器坏的时候，包状态还是 `Ok`，缺的是别名和两个值。包能用、`wt` 找不到，这两件事可以同时成立。

## 坏一半的样子

三处可以单独坏，症状都是黑框，动手前先分清是哪一处：

| 坏在哪 | 表现 | 先做什么 |
| --- | --- | --- |
| 包没登记 | `Get-AppxPackage` 查不到，或 `Status` 不是 `Ok` | 从 Store 重装 |
| 别名没了 | `wt` 报「不是内部或外部命令」，包状态却是 `Ok` | 重新登记包 |
| 值没了 | `wt` 能开窗口，新开的控制台却还是 conhost | 补两个 GUID |

这台机器坏的是后两处同时发生。只补别名不补值，`wt` 能开，默认终端还是 conhost；只补值不补别名，设置里选得动，命令行走不出去。

## 修

先补别名。`InstallLocation` 从包里现取，别手抄版本号：

```powershell
$pkg = Get-AppxPackage -Name Microsoft.WindowsTerminal
Add-AppxPackage -Register (Join-Path $pkg.InstallLocation 'AppxManifest.xml') -DisableDevelopmentMode
```

这条命令重新登记当前用户的包注册，别名和 COM 类一起回来。再写两个值：

```powershell
$k = 'HKCU:\Console\%%Startup'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty -Path $k -Name DelegationConsole  -Value '{2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}'
Set-ItemProperty -Path $k -Name DelegationTerminal -Value '{E12CFF52-A866-4C77-9A90-F570A7AA2C6B}'
```

设置界面里也有同一个开关，Windows Terminal 设置里的「启动 → 默认终端应用程序」，选 Windows Terminal 即可，写的就是这两个值。

改完不会影响已经开着的窗口。委派发生在创建控制台的那一刻，之后由接手的宿主管着整个会话，改注册表迁移不过去，得新开一个。

整个过程不用重启，也不用清缓存：每次创建控制台都现查委派登记，下一个窗口就按新值走。

## 顺带一个同源的问题：`powershell` 也在两个地方解析

同一台机器上，从 Win+R 敲 `powershell` 和从终端里敲 `powershell`，落到两个不同的 exe。

Win+R 走的是 ShellExecute，查 `HKCU\Software\Microsoft\Windows\CurrentVersion\App Paths\powershell.exe`，这台机器上它的默认值是 `C:\Program Files\PowerShell\7\pwsh.exe`。终端里走 PATH，`powershell.exe` 只有 `C:\Windows\System32\WindowsPowerShell\v1.0` 那一份，是 5.1。

这个值可以手工改：把默认值指向 7 的 `pwsh.exe`，Win+R 就落到 7。它只影响 ShellExecute 那条路——Win+R、快捷方式、任务栏跳转；不影响命令行里敲的 `powershell`。

PATH 第 1 项就是 `C:\Program Files\PowerShell\7`，但那个目录里只有 `pwsh.exe`，没有 `powershell.exe`。所以「7 已经排在 PATH 最前面」和「敲 `powershell` 还是 5.1」同时成立。

要改 App Paths，`Get-Item` 拿到的键是只读的，`SetValue` 会报 `Cannot write`。得开可写句柄：

```powershell
$k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey(
    'Software\Microsoft\Windows\CurrentVersion\App Paths\powershell.exe', $true)
$k.SetValue('', 'C:\Program Files\PowerShell\7\pwsh.exe')
$k.Close()
```

## 一条命令验

```powershell
# Which console host does a new window get, and is delegation registered?
"wt alias:"
Get-Command wt.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
"package:"
Get-AppxPackage -Name *WindowsTerminal* | Select-Object Name, Version, Status
"startup key:"
Get-ItemProperty 'HKCU:\Console\%%Startup' -ErrorAction SilentlyContinue |
    Select-Object DelegationConsole, DelegationTerminal
"this console:"
"WT_SESSION=$env:WT_SESSION"
Add-Type -Namespace W -Name N -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n);
'@
$sb = New-Object System.Text.StringBuilder 256
[void][W.N]::GetClassName([W.N]::GetConsoleWindow(), $sb, 256)
"class=$sb"
```

「this console」那两行要在**新开**的窗口里跑。老窗口保留的是启动时的宿主，修好也不会变。

四项输出里只有这两行跟当前窗口有关，其余三项是配置状态。配置都对、这一项还是 `ConsoleWindowClass`，多半是因为这个窗口在改之前就开着。

判断默认终端有没有生效，看 `WT_SESSION` 和窗口类名，不看窗口长得像不像——黑框可以配色、可以调字号，类名不会变。

## 两件常被混成一件的事

`wt` 能不能用，和默认终端是不是 WT，是两件事。前者是包注册与别名，后者是委派登记。`wt` 能开窗口、新开的终端却还是黑框，说明只缺后一半。
