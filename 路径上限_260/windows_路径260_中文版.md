# Windows 路径 260 字符上限：文件明明在，Python 却报 No such file or directory

一个用 `\\?\` 前缀写进去的文件，紧接着用普通路径去读，Python 报 `FileNotFoundError [Errno 2] No such file or directory`——文件明明就在磁盘上，几秒前才写成功。cmd 说「系统找不到指定的路径」，.NET 说「Could not find a part of the path」，没有一处告诉你是**路径太长**。这是 Windows 的 `MAX_PATH` 上限在起作用：路径默认最多 260 字符，而且这 260 里还含着末尾的空终止符，实际可用的只有 259。本文在这台 `LongPathsEnabled=0` 的机器上把边界量出来（259 通、260 断），再让六个入口去碰同一条超限路径，看谁报错、谁报错得诚实、谁能绕过去。

## 先把路径做过 260

构造不挑机器：在 `%TEMP%` 下用 `\\?\` 前缀建一条 60 层的目录树，树底写一个文件——这条路径超过了 260 字符（确切长度取决于你的 `%TEMP%` 路径有多长，脚本跑完会打印 `DEEPFILE_LEN`；只要越过 260，撞的是同一道坎）。`\\?\` 是 Win32 的长路径前缀，带上它就能写出普通路径写不出的深度（下一节细说）。然后用普通路径去碰它，先把边界钉死——同一条树里放两个文件，完整路径一个正好 259 字符、一个正好 260 字符：

```python
# 完整路径长度正好 259 和 260 的两个文件，都用 \\?\ 写入
for target in (259, 260):
    n = target - len(b) - 1          # b 是所在目录
    with open("\\\\?\\" + os.path.join(b, "x" * n), "w") as f:
        f.write("ok")
# 再用普通路径（不带前缀）逐个打开
```

普通路径打开的结果：**259 字符成功，260 字符失败**（`FileNotFoundError`）。差一个字符，一边能读一边读不到。这不是巧合——`MAX_PATH` 定义的是 260，含末尾那个看不见的空终止符，所以路径字符串本身最多 259 个字符。[微软的文档](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation)把结构写得很直白：「drive letter, colon, backslash, name components separated by backslashes, and a terminating null character」，例子就是「D:\ 后跟 256 字符的路径串 + \<NUL\>」。文档里还顺手给了一个最常见的踩坑场景：「you may hit this limitation if you are cloning a git repo that has long file names into a folder that itself has a long name」——往一个本身就长的目录里克隆一个文件名很长的仓库。

## 同一条超限路径，六个入口六种结果

拿那个超限、却确实存在的文件，让六个入口去碰（这台机器 `LongPathsEnabled=0`，Python 3.12 自带 longPathAware 清单也照样被上限卡住——清单和注册表要同时满足才生效，见下节）：

| 工具 | 普通路径 | 报错原文 | 带 `\\?\` 前缀 |
| --- | --- | --- | --- |
| Python 3.12 `open()` | ✗ | `FileNotFoundError [Errno 2] No such file or directory` | ✓ 读到内容 |
| .NET（PS 5.1）`File.ReadAllText` | ✗ | `Could not find a part of the path` | ✓ 读到内容 |
| cmd `dir` | ✗ | `The system cannot find the path specified.` | —（cmd 不认前缀） |
| PowerShell 5.1 `Remove-Item -Recurse` | ✗ | `Could not find a part of the path` | ✓ 删除成功 |
| node v22 `fs.readFileSync` | ✓ 读到内容 | — | — |
| git `clone` 到深目录 | ✗ | `fatal: could not create leading directories …: Filename too long` | —（git 不收前缀） |

几个值得停一下的点。其一，**前四种工具没有一种说「路径太长」**：Python 说文件不存在，.NET 和 PowerShell 说「找不到路径的一部分」，cmd 说「找不到指定的路径」。文件确实在——它是几秒前用 `\\?\` 写进去、又能用 `\\?\` 读回来的——所以这些「找不到」全是路径长度在报警，只是报的是「找不到」这个误导人的词。node 是这台机器上的例外，这条超限路径它照样读得出来；同一台机器、同一条路径，不同工具给出不同答案，别拿一个工具的行为去推另一个。其二，**git 是唯一说实话的**：`Filename too long`，一眼就知道是长度问题，退出码 128。其三，`\\?\` 前缀不是万能钥匙：Python、.NET、PowerShell 认它，cmd 和 git 不认。

## 260 从哪来，`\\?\` 是什么

`MAX_PATH = 260` 是 Win32 文件 API 的老上限，含空终止符。微软留了两条出路。

![路径长度的一道坎：普通路径 0 到 259 字符读得到——MAX_PATH=260 含末尾空终止符，所以路径串实际只到 259；越过 260 进超限区，普通路径只报「找不到」、不报「太长」。超限区里两条出路通到约 32,767 字符：出路 A 是给路径加长路径前缀（python / .NET / PowerShell 认，cmd / git 不认）；出路 B 是注册表 LongPathsEnabled=1 且应用清单带 longPathAware（系统级正路，两个条件要同时满足）。](assets/fig1_path_axis.png)

第一条是 `\\?\` 前缀：路径以它开头，API 就把后面的字符串「以最小改动」直接交给系统，上限从 260 提到约 32,767 字符。代价是规则变严——只能是绝对路径，不能用正斜杠 `/` 当分隔符，不能用 `.` 或 `..`，相对路径一律仍受 `MAX_PATH` 限制。UNC 路径对应 `\\?\UNC\server\share` 这种写法。前缀本身不属于路径，只是告诉系统别再做规范化。

第二条是给应用开「长路径」开关，要**两个条件同时满足**：注册表 `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem` 下的 `LongPathsEnabled`（REG_DWORD）设为 1，**并且**应用清单里带 `longPathAware` 元素。这台机器注册表是 0，所以哪怕 Python 3.6+ 早已声明 longPathAware，普通路径照样撞墙。注册表那个开关也能走组策略：计算机配置 → 管理模板 → 系统 → 文件系统 → 「启用 Win32 长路径」。文档特别提醒：注册表值按进程缓存、改了可能要重启才全局生效；而且「shell 和文件系统的要求不一样」——用 API 能建出来的路径，资源管理器界面未必认。

## git 这一角：配置开了也不灵

git 在深目录上的表现值得单说，因为「开 `core.longpaths`」是网上最常见的偏方，而它在这台机器上并不灵。默认配置下 `git clone` 到深目录里的目标，报 `Filename too long`、退出 128——连目录都建不出来，至少败得明白。把 `core.longpaths=true` 打开（用 `-c` 或临时 `GIT_CONFIG_GLOBAL` 都试了），对象下载阶段过去了（打印 `done.`），但 checkout 阶段抛出 `fatal: this operation must be run in a work tree`，跟着 `warning: Clone succeeded, but checkout failed`，退出码还是 128，工作区里一个文件都没落下来。对照实验：同样开 `core.longpaths=true`，克隆到短路径目录，退出码 0、文件齐活——所以失败不是这个配置本身坏了，是它和深路径撞在一起时的毛病（这台机器 git 2.55.0.windows.3、注册表 0 的实测；换版本未必重现）。结论是：别把 `core.longpaths` 当深路径的解药，真要克隆到深目录，先把路径缩短，或者把注册表开关打开。

## 怎么办

按成本从小到大：

- **缩短路径**，最一劳永逸。把项目挪到浅根目录（比如 `D:\p` 而不是「用户目录下一长串 + 层层嵌套」），`node_modules` 是最常见的受害者——npm 的深嵌套加长包名，轻松突破 260。
- **`\\?\` 前缀**，适合脚本里逐个文件操作（读、写、删都实测可用），但记住它只认绝对路径、不带 `.`/`..`，而且 cmd、git 这类工具不收。
- **打开注册表开关**（`LongPathsEnabled=1` 或组策略那条），这是系统级的正路，但要求每个应用自己声明 longPathAware——Python 3.6+、新版 .NET 声明了，老工具未必；改注册表要管理员权限，本文这台机器没动它（值是 0），开关打开后的效果以微软文档为准。
- **git 深目录**：先缩短路径；`core.longpaths` 在本文的环境下救不了 checkout。

## 判据

「No such file or directory」不一定是文件没了——在 Windows 上它更常意味着路径越过了 259 字符这道坎，而多数工具只报「找不到」、不报「太长」。再撞上这种「找不到」，先数字符，再找文件。

---

环境与复现：Windows build 26300.10251，PowerShell 5.1.26100.10248，Python 3.12.14，node v22.23.3，git 2.55.0.windows.3；`HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled = 0`。复现脚本 `probe-maxpath.ps1`（建深树、钉边界、跑工具矩阵，只在 `%TEMP%` 下写删），跑法写在脚本头部注释里。