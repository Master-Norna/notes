# setx 报了成功，当前窗口却看不到：环境块是启动时的快照

在终端里跑 `setx MY_VAR hello`，回来的是这样一行（中文系统实测）：

```
成功: 指定的值已得到保存。
```

再用 `Get-ChildItem Env:` 查当前进程的环境变量，列表里没有 MY_VAR。setx 没有骗人：值确实写进去了，就在注册表里；但 `Get-ChildItem Env:` 读的是当前进程自己的环境块，这块内存在进程创建的那一刻就复制好了，setx 不碰任何已在运行的进程。

一句话答案：**环境块是进程启动时的快照，setx 只写注册表**。修法也直接：新开一个终端窗口就有；当前窗口也要用的话，`$env:MY_VAR = 'hello'` 补一行，或从注册表读出来写进当前进程。

机器是 Windows 11 26H2（build 26300.10251），Windows PowerShell 5.1.26100.10248 与 PowerShell 7.6.11。下面的输出全部在两个壳里各跑过一遍，除变量名后缀外逐项一致；探针是本目录的 [probe-env.ps1](probe-env.ps1)，`-Tag` 换个名字就能复跑。

## 三本账

环境变量分三层存放，写的人和读的人各不相同：

| 层 | 放在哪 | 谁能写 | 谁能读 |
| --- | --- | --- | --- |
| Machine | `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | `setx /M`，要管理员 | 所有用户的新进程 |
| User | `HKCU\Environment` | `setx`、.NET API、系统属性 | 该用户的新进程 |
| Process | 内存，每个进程一块 | 进程自己：`$env:`、.NET 的 Process 层 | 它自己和它派生的子进程 |

探针里的变量叫 `YAN_PROBE_SETX_51`，5.1 里跑出来是这样：

```
Shell: 5.1.26100.10248 (Desktop)
Var: YAN_PROBE_SETX_51
Before            Machine=[] User=[] Process=[] Env-Drive=[False]
AfterApiSet       Machine=[] User=[from-api] Process=[] Env-Drive=[False]
  child cmd.exe sees: [%YAN_PROBE_SETX_51%]
  child python os.environ: ABSENT
  setx said:  成功: 指定的值已得到保存。 (exit=0)
AfterSetx         Machine=[] User=[from-setx] Process=[] Env-Drive=[False]
  registry: YAN_PROBE_SETX_51 REG_SZ from-setx
  child cmd.exe sees: [%YAN_PROBE_SETX_51%]
AfterProcessFix   Machine=[] User=[from-setx] Process=[from-setx] Env-Drive=[True]
  child cmd.exe sees: [from-setx]
AfterCleanup      Machine=[] User=[] Process=[from-setx] Env-Drive=[True]
  registry clean: yes
```

逐行读。先用 .NET API 把值写进 User 层：注册表里有了 `from-api`，当前进程的 `Process` 和 `Env:` 盘都是空的；随手起的两个子进程也看不见——cmd 原样打出 `[%YAN_PROBE_SETX_51%]`，它的环境块里同样没有这个变量，这串百分号引用就按普通字符处理了；python 的 `os.environ` 里是 ABSENT。再换 setx 写：User 层变成 `from-setx`，当前进程和子进程照旧什么都看不到。`registry:` 那行是 `reg query HKCU\Environment` 读回来的：setx 写的是 `REG_SZ` 类型。

最后两行是修法和清理。修法：把 User 层的值写进当前进程的 Process 层，`Env-Drive` 立刻变 True，同一个 cmd 子进程马上打出 `[from-setx]`——子进程看到的永远是父进程的块，这一行是全文最直接的证据。清理：注册表删回空之后，当前进程的 Process 层里还留着 `from-setx`、`Env-Drive` 还是 True——进程块不随注册表的删除而变，三本账各走各的。

![环境变量三层与进程树：setx 写进注册表的 User 层，值在那里；当前窗口的环境块是启动时的快照，里面没有；子进程继承旧快照，也没有；把注册表的值写进 Process 层后，当前窗口和它的子进程立刻看到；从 explorer 新起的终端窗口取新快照，能看到](assets/fig1_three_layers.png)

## setx 只写注册表

setx 的[文档](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx)把这句话说死了：

> This command writes variables to the master environment in the registry. Variables set with setx variables are available in future command windows only, not in the current command window.

写进注册表里的主环境；用 setx 设的变量只对以后的命令窗口生效，当前命令窗口没有。全文的内容都从这一句里长出来。

两个附带说明。一是 `/M`：带上它，setx 写的是系统级的 Environment（HKLM 下），要管理员权限，影响所有用户；本篇的实验都在用户级。二是 1024 字符的上限，文档同一页写着——喂它 1100 个字符，setx 裁断之后照样报成功：

```
警告: 正保存的数据被裁断到 1024 字符。 成功: 指定的值已得到保存。
```

从注册表读回来，长度正好 1024（[probe-regtype.ps1](probe-regtype.ps1)，两壳一致）。裁断不改退出码，还是 0；文档还提醒，裁过的文本若覆盖到已有变量，原有数据可能就丢了。要存长路径、长列表的变量，这里就是坑。

## 写进去的值，类型不止一种

`reg query HKCU\Environment /v 名字` 能看类型。四种写法各存一次，两壳结果相同：

| 写法 | 注册表类型 | 存下的内容 |
| --- | --- | --- |
| `setx NAME plain-value` | `REG_SZ` | `plain-value` |
| `setx NAME '%COMSPEC%\probe'` | `REG_EXPAND_SZ` | `%COMSPEC%\probe`，引用原样 |
| `[Environment]::SetEnvironmentVariable('NAME','%COMSPEC%\probe','User')` | `REG_SZ` | `%COMSPEC%\probe` |
| `setx NAME '~COMSPEC~\probe'` | `REG_SZ` | `~COMSPEC~\probe` |

三个地方值得停一下。一，setx 碰到 `%COMSPEC%` 并不展开它，存成 `REG_EXPAND_SZ`、引用原样保留；[注册表值类型文档](https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-value-types)对 `REG_EXPAND_SZ` 的定义就是「含有未展开的环境变量引用，例如 %PATH%」。用 .NET API 的 User 层读回这个变量，拿到的是展开后的 `C:\WINDOWS\system32\cmd.exe\probe`——API 读的时候会展开。二，同一个值走 .NET API 写，存的却是 `REG_SZ`；再用 User 层读回，还是字面的 `%COMSPEC%\probe`。`REG_SZ` 不在会展开的类型里，这个引用就是个死字面量，读到的永远是百分号本身。同一对百分号，两条写入路，两种类型。三，文档里的 `~VAR~` 转义——说法是波浪号换成百分号、存成 `%VAR%`——在本机没复现：`~COMSPEC~\probe` 连波浪号一起原样存了，类型 `REG_SZ`。

## 为什么新窗口行，旧窗口的新标签不行

新开的终端窗口是新生成的进程，快照取的是注册表里的最新值；setx 文档的原话就是 available in future command windows only。机制上有文档可依的一处是 [WM_SETTINGCHANGE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange)：环境变量这类设置变化后应当广播这条消息、lParam 填 "Environment"（文档原话：To effect a change in the environment variables for the system or the user, broadcast this message with lParam set to the string "Environment"），收到消息的进程应当据此重读自己用到的设置。你机器上这条链通不通，不用猜：新开一个终端窗口，跑一次 `Get-ChildItem Env:`，一行就有答案。

反过来，旧窗口里开新标签不行：新标签拉起的 shell 进程，父进程还是那个一早开着的终端进程——它的块是启动时拍的快照，子进程继承来的还是那份旧的。探针里 cmd 子进程打出字面量 `[%YAN_PROBE_SETX_51%]`，新标签是同一个道理；Windows Terminal 里开新标签页、在旧 PowerShell 窗口里再起一个 cmd，都属于这一类。

## 当前窗口的三条修法

| 修法 | 改的是哪本账 | 边界 |
| --- | --- | --- |
| 新开一个终端窗口 | 不改任何账，新进程取新快照 | 旧窗口照旧看不到；当前窗口的现场（目录、历史、后台作业）留在旧窗口里 |
| `$env:MY_VAR = 'hello'` | 当前进程的 Process 层 | 只对当前窗口和它之后派生的进程有效；关窗就没；不写注册表 |
| 从注册表读出来写进 Process | 同上，值取自注册表 | 适合要注册表里那份值、而不是手敲一遍的场合 |

第三条就是探针里量过的那一行：

```powershell
[Environment]::SetEnvironmentVariable(
    'YAN_PROBE_SETX_51',
    [Environment]::GetEnvironmentVariable('YAN_PROBE_SETX_51', 'User'),
    'Process')
```

写完 `Env-Drive=[True]`，子进程马上看得到。`$env:MY_VAR = 'hello'` 写的是同一层，只是值来自键盘。要让变量留下来，顺序是先 `setx`（或 .NET API）写注册表、再 `$env:` 补当前会话——上面三条没有一条会回写注册表，`$env:` 的改动也不碰注册表，两本账各改各的。彻底一点的办法是注销重登，整个会话的环境重建一遍；为一个变量通常不值得。

## 先查哪本账上有它

`reg query HKCU\Environment /v 名字` 查注册表这本账，`Get-ChildItem Env:名字` 查当前进程这本账。前者有、后者没有，说明 setx 没有失败——只是这个窗口生在了变量之前。新开一个终端，或者 `$env:` 补一行，两本账就齐了。
