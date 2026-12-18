# 目录明明在、Test-Path 说不存在，Remove-Item 还删错了目录：PowerShell 路径里的 `[ ]` 是通配符

带方括号的目录名不算稀奇：版本目录 `v1.0[beta]`、Next.js 生成的路由目录 `[id]`、`[slug]`，下载下来的 `myFile[1].txt`——最后这个，官方 Remove-Item 文档里就有专门示例。问题出在这些路径交给 PowerShell cmdlet 的 `-Path` 参数时：`-Path` 是通配符参数，`[beta]` 在里面不是「四个字母加一对括号」，而是「匹配 b、e、t、a 里任意一个字符」。后果有两种，本机在 Windows PowerShell 5.1 与 PowerShell 7.6 下实测：目录里没有近似名时，工具说「不存在」——目录明明在；有近似名时，操作落到别人身上——`Remove-Item` 能把另一个目录删得无声无息。

解法也简单：换 `-LiteralPath`。文档原话是它 "is used exactly as it's typed. No characters are interpreted as wildcards."。陷阱在于不指定参数名时，默认的就是 `-Path`。

## 模式怎么匹配

拿真目录 `v1.0[beta]` 举例。`-Path` 收到这个字符串，会把它拆成两段：字面量 `v1.0`，加上字符类 `[beta]`。字符类匹配恰好一个字符，取自集合 {b, e, t, a}。所以这个模式匹配的是「`v1.0` 后面跟一个字符」的名字：`v1.0b`、`v1.0e`、`v1.0t`、`v1.0a` 都中；真目录 `v1.0[beta]` 在 `v1.0` 后面是六个字符 `[beta]`，模式只肯收一个，匹配不上。探针还试了 `v1.0[b]`——`[b]` 同样是字符类，同样只匹配 `v1.0b` 这种四个字符的名字。

![模式 v1.0[beta] 被拆成字面量 v1.0 加字符类 [beta]，只匹配「v1.0 后跟 b/e/t/a 中一个字符」。真目录 v1.0[beta] 后面是六个字符，匹配不上；诱饵目录 v1.0b 的 b 在集合里，命中。场景 A 只有真目录时模式谁都匹配不上，工具报「不存在」；场景 B 多了诱饵，模式命中诱饵，读、进、删全部落到诱饵身上。](assets/fig1_pattern_match.png)

由此有两个推论。一，Windows 上 `*` 和 `?` 进不了文件名（Win32 命名规则的保留字符），实际路径里能出现的元字符只有 `[` 和 `]` 两枚；Linux 上除 `/` 和 NUL 外任何字节都能进文件名，`* ? [ ]` 四枚都能出现，跨平台脚本里问题更宽。二，带方括号的目录名越来越常见：Next.js 的路由目录 `[id]`、`[slug]` 是框架自己生成的，开发者没有回避的余地。

## 两种下场

探针 [probe-pswild.ps1](probe-pswild.ps1) 在 %TEMP% 下构造两个场景，两个壳各跑一遍：场景 A 只有真目录 `v1.0[beta]`，没有近似名；场景 B 另放一个模式恰好能匹配的诱饵目录 `v1.0b`。

| cmdlet | A：无近似名 | B：有诱饵 `v1.0b` |
| --- | --- | --- |
| `Test-Path -Path` | **False**——目录在，说不存在 | **True**——验的是诱饵 |
| `Get-ChildItem -Path` | 静默 0 项，不报错 | 列出**诱饵目录** |
| `Set-Location -Path` | 报错 Cannot find path ... does not exist | **走进诱饵目录** |
| `Remove-Item -Path -Recurse -Force` | 无错误，目录还在 | **删掉诱饵、真目录留着，全程无错误** |

两壳输出逐项一致，只有报错文案语言不同：5.1 打英文，7 在本机打中文。同一个路径换 `-LiteralPath`，场景 A 里 Test-Path 报 True、Get-ChildItem 数出 1 项——问题不在目录，在 `-Path` 对字符串的解释。

两个细节值得单独点名。一是 `Get-Content` 的报错文案（场景 A）："An object at the specified path ...\v1.0[beta]\inside.txt does not exist, or has been filtered by the -Include or -Exclude parameter."——命令里根本没有 -Include 和 -Exclude，报错却把嫌疑往它们身上引；目录不是被筛掉了，是模式压根没匹配上。二是 Remove-Item 在场景 A 的「无错误、目录还在」：通配符匹配到 0 个目标，删除 0 个也算成功。场景 B 的 Get-ChildItem 是另一种长相：有输出、输出看着正常——内容只是诱饵目录的。0 项会让你回头查路径，「看着正常的输出」只会让你继续往下走。

最常见的脚本模式也会中招——先查再建：

```powershell
if (-not (Test-Path $dest)) { New-Item -ItemType Directory -Path $dest }
```

`$dest` 带方括号时，Test-Path 说 False，走进分支，New-Item 却报 "An item with the specified name ... already exists"（两壳实测）。同一个目录，两个工具两个答案。修在查的那一侧：检查用 `Test-Path -LiteralPath`；或者不查、直接 New-Item，把「already exists」的报错接住当「已在、跳过」。

## -LiteralPath 的覆盖面

探针把 22 个常用 cmdlet 逐一查了参数表（E2，两壳结果一致）：19 个有 `-LiteralPath`——Test-Path、Get-Item、Get-ChildItem、Get/Set/Add-Content、Set/Push-Location、Remove/Copy/Move/Rename-Item、Resolve-Path、Split-Path、Clear-Content，加上 ItemProperty 四兄弟。没有的三个各有各的原因：`New-Item`（唯一缺它的常用者）、`Join-Path`（纯字符串拼接，不碰文件系统）、`Get-Location`（不收路径参数）。

New-Item 缺 `-LiteralPath` 不算事：创建走 `-Path`，而 `-Path` 创建时按字面名建，`v1.0[beta]` 原样落盘。问题集中在读、写、进、删这一片默认 `-Path` 的操作上。

## 转义有门路，但别用

能不能用反引号把 `[ ]` 转义后塞给 `-Path`？实测靠不住，两个壳不一致，同壳里两个 cmdlet 也不一致：同一个转义模式 `` v1.0`[beta`] ``，`Get-ChildItem -Path` 在 5.1 数出 0 项（找不到真目录）、在 7 数出 1 项（找到了）；`Test-Path -Path` 两壳都报 True——5.1 里这两个 cmdlet 对同一模式的解释都对不上。文档的 -Path 说明也只写 "Wildcard characters are permitted"，没有承诺任何转义字符。

`-LiteralPath` 才是为这件事设计的参数，两壳行为一致。微软自己的文档也这么用：Remove-Item 的示例 6「Deleting files with special characters」删 `myFile[1].txt`，筛文件名用 ``-Like '*`[*'``（反引号转义在 -Like 里有效，那是字符串比较），删除用 `Remove-Item -LiteralPath`。

## 删之前先看 -WhatIf

拿不准路径里有没有元字符时，删除前先跑一次 `Remove-Item -Path $p -Recurse -Force -WhatIf`：WhatIf 按和真删除相同的通配符规则解析，它打出来的 target 就是真实落点。场景 B 的布局下，-WhatIf 打出来的是：

```text
What if: Performing the operation "Remove Directory" on target "C:\...\yan-wild-51\b-dir\v1.0b".
```

是诱饵，不是你递进去的目录——看到这种 target 就该停手。7 里同一条命令打的是同一句话的中文版。

顺带一个陷阱：`-LiteralPath` 不收管道输入（文档参数表里它的 Value from pipeline 是 False），名字字符串经管道进 cmdlet 只能绑到 `-Path`。用 `-LiteralPath` 枚举完、再把名字管道给另一个 cmdlet，通配符会复活：实测含方括号的 FullName 走 `-Path` 匹配不到任何东西，`Remove-Item -WhatIf` 一行输出都没有——静默不干活，和场景 A 同病；套一层 `ForEach-Object { Remove-Item -LiteralPath $_ }` 把目标交给 -LiteralPath，打出来的才是真目录。

## 判据

`-Path` 是通配符参数，`-LiteralPath` 是字面量参数，不指定参数名时默认是 `-Path`。路径里带 `[ ]` 的两种下场——「说不存在」和「作用到别人身上」——都比报错更危险：前者让你以为目录不在而重新建，后者让删除「成功」完成。不是自己起的路径——框架生成的、下载来的、变量拼出来的——一律 -LiteralPath；已经拿到手、拿不准的路径，删前先问一句 -WhatIf。

---

环境与复现：Windows build 26300.10251；Windows PowerShell 5.1.26100.10248、PowerShell 7.6.11；探针脚本与本文同目录，两个壳各跑一遍（只在 %TEMP% 下写删），报错文案取自 5.1 的运行输出。来源：Microsoft Learn 的 Remove-Item 文档（-LiteralPath 参数说明、示例 6「Deleting files with special characters」，learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item，2026-12-17 访问）。