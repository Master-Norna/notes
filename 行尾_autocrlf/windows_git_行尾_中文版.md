# Windows 上克隆下来，同一个文件的 SHA-256 变了：Git 在检出时换掉了行尾

同一份源码、同一个 commit，用 `core.autocrlf=false` 检出是 4 个字节，用 `true` 检出是 6 个字节。SHA-256 从 `911169dd…` 变成 `58055bdc…`。

文件没坏，Git 也没坏。`core.autocrlf` 在检出时把 LF 换成了 CRLF，哈希器看到的是换过之后的字节。

拿一个只有两个文件的仓库试一遍：`lf.txt` 提交时是 `a\nb\n`，`crlf.txt` 是 `a\r\nb\r\n`。用 `core.autocrlf=true` 和 `false` 各克隆一次：

| 位置 | 字节数 | SHA-256 | 字节 |
| --- | --- | --- | --- |
| 对象库里的 `lf.txt` | 4 | `911169dd…` | `61 0a 62 0a` |
| `autocrlf=false` 的工作副本 | 4 | `911169dd…` | `61 0a 62 0a` |
| `autocrlf=true` 的工作副本 | 6 | `58055bdc…` | `61 0d 0a 62 0d 0a` |
| 加 `*.txt -text` 后，`autocrlf=true` 的工作副本 | 4 | `911169dd…` | `61 0a 62 0a` |

`autocrlf=true` 那一行，`lf.txt` 的哈希和 `crlf.txt` 一模一样——两个文件在磁盘上成了同一串字节。

## `git status` 却是干净的

在 `autocrlf=true` 的克隆里，`git hash-object lf.txt` 返回 `422c2b7a…`，和对象库里的 blob 一致；`git status --porcelain` 输出为空。

Git 不是拿磁盘字节直接算哈希。它按 `.gitattributes` 与 `core.autocrlf` 把工作副本过滤一遍，再算。检出时 LF → CRLF，提交时 CRLF → LF，两头抵消，对象库里始终是 LF。

外部哈希器不在这套过滤里。`Get-FileHash`、`sha256sum`、安装包的校验和、`provenance.json` 里记的哈希，看的都是磁盘上的字节。两边都没错，只是量的不是同一层。

`core.autocrlf` 有三个常用值，差别就在这两头：

| 值 | 提交时 | 检出时 | 适合 |
| --- | --- | --- | --- |
| `true` | CRLF → LF | LF → CRLF | Windows 上只写代码 |
| `input` | CRLF → LF | 不转 | Windows 上写、仓库里要 LF |
| `false` | 不转 | 不转 | 快照、逐字节核验 |

Git for Windows 安装时会往系统级配置里写 `true`，所以一台新机器第一次克隆就开始转换。`git config --system core.autocrlf` 能看到它，输出为空才说明没设。

Git 自己判断一个文件是不是文本，只看开头一段字节里有没有 NUL。没有 NUL 就当文本，有就当二进制。这个判断不看扩展名，也不看你在 Windows 上双击能不能打开：一个全是 ASCII 的 `.bin` 会被当文本，一个夹了 NUL 的 `.txt` 会被当二进制。`text=auto` 用的就是这条规则。

`-text` 绕开这条规则：不判断、不转换。它不会让 Git 停止 diff，只要没有 NUL，diff 照旧按行出。

反过来的事故也有：工作副本是 CRLF、`core.autocrlf=false`，`git add` 之后对象库里存的就是 CRLF。别人在 Linux 上克隆，每一行都多一个 `\r`，脚本第一行成了 `#!/bin/bash\r`，跑起来报 `bad interpreter: No such file or directory`。这时 `git ls-files --eol` 会显示 `i/crlf w/crlf`，一眼能看出来。

## 什么时候会撞上

需要逐字节一致的文件都会撞上：上游源码快照要拿 `SHA256SUMS` 核对，可复现构建要在两台机器上编出同一份二进制，`fixtures/` 里的字节被测试按哈希断言，发布核验要拿远端 raw 的字节与本地比。

这份笔记仓库里，`vendor/` 与 `fixtures/` 两个目录被标了 `-text`，起因是第一种：上游快照要按原字节核对，而 Windows 检出把 LF 换成 CRLF 之后，`provenance` 里记的 SHA-256 一个都对不上。同一个文件在 Linux 上算出来是一个值，Windows 上算出来是另一个值，两边都能正常打开、正常跑。

## `-text` 不是「当二进制」

`.gitattributes` 里的 `-text` 只是关掉行尾转换，不是把文件标成二进制。Git 仍然按文本 diff、按行合并，只是检出和提交都不动字节。

三种写法：

| 写法 | 含义 |
| --- | --- |
| `* text=auto` | Git 自己判断，文本文件在检出时按平台转换 |
| `*.txt text` | 强制当文本，按 `core.eol` / `core.autocrlf` 转换 |
| `*.txt -text` | 不转换，工作副本与对象库逐字节一致 |

`-text` 的优先级高于 `core.autocrlf`。上面实验里 `autocrlf=true` 的克隆仍然拿到 4 字节，就是因为 `.gitattributes` 先说话。

容易和它混的是 `eol=lf`：

| 属性 | 工作副本 | 提交时 | 还是文本吗 |
| --- | --- | --- | --- |
| `*.txt text eol=lf` | 强制 LF | CRLF → LF | 是，按行 diff、合并 |
| `*.txt -text` | 原样 | 原样 | 是，但 Git 不当它需要转换 |

`eol=lf` 解决的是「检出别给我 CRLF」，`-text` 解决的是「一个字节都别动」。快照、夹具、基线文件要后者；源码用前者更合适，至少合并时还能按行处理。

要固定的往往是一整片目录：

```text
**/vendor/** -text
**/fixtures/** -text
```

这两行落在仓库里，跟着 commit 走；`core.autocrlf` 是每台机器的本地配置，克隆的人不一定和你一样。要保证别人也拿到同样的字节，写在 `.gitattributes` 里，别只改自己的 config。

## 核验时比哪一层

同一份文件有三个哈希可算，先定比哪一个：

```powershell
# 工作副本的字节
Get-FileHash .\lf.txt -Algorithm SHA256

# 如果现在提交，会进对象库的哈希（按属性过滤）
git hash-object .\lf.txt

# 对象库里那个 blob 的哈希
git rev-parse HEAD:lf.txt

# 对象库里的原始字节
git cat-file blob HEAD:lf.txt > blob.bin
```

前两个在 `autocrlf=true` 的克隆里会分叉：`Get-FileHash` 是 `58055bdc…`，`git hash-object` 是 `422c2b7a…`。第三个在两个克隆里相同。第四个与第三个配套，拿到的是 LF 的 4 个字节。

`git archive` 也不走工作副本的过滤器：

```text
git archive --format=tar -o export.tar HEAD
```

导出的 `lf.txt` 是 4 字节 LF，和对象库一致。要核「提交树能不能跑」，用它或 `git clone`，别拿工作副本的哈希当提交树的哈希。

`git ls-files --eol` 能把全仓库的行尾一次列出来：

```text
i/lf    w/crlf  attr/                 	lf.txt
i/lf    w/lf    attr/-text            	snapshot.txt
```

`i/` 是索引里的行尾，`w/` 是工作副本的，`attr/` 是生效的属性。`i/lf w/crlf` 正是 `autocrlf=true` 下的正常样子；`attr/-text` 的文件应该两头一致。先看哪一批文件的 `w/` 与 `i/` 对不上，再决定改属性还是改 config，比逐个算哈希快。

## 远端 raw 与本地差的那几行

推送后拿 GitHub 的 raw 地址核字节，会遇到另一种差：本地工作副本是 CRLF，raw 是 LF，两者字节数正好差行数。这不是推送出错。

把对象库里的 blob 取出来比：

```text
git cat-file -p HEAD:路径/文件.txt > local.bin
```

`git cat-file` 拿的是对象库的字节，不受检出配置影响。它与 raw 相同，就说明仓库里存的是对的，只是本地检出换过行尾。反过来，如果 raw 与工作副本相同而对象库不同，那才是推错了东西。

## 已经克隆坏了，怎么换回 LF

删掉文件再 `git checkout --` 不够。默认检出仍按 `autocrlf=true` 走，拿回来的还是 6 字节：

```text
Remove-Item lf.txt
git checkout -- lf.txt                 # 6 bytes
git checkout-index --force -- lf.txt   # 6 bytes
```

要么这次检出关掉转换：

```text
git -c core.autocrlf=false checkout -- lf.txt   # 4 bytes
```

要么让仓库里的 `.gitattributes` 先说话（`-text`），再删掉重检。已经检出的文件不会因为改了属性就自动重写，得让它重新过一次 checkout。

整台机器都想要原字节，就把 `core.autocrlf` 设成 `false`：

```text
git config --global core.autocrlf false
```

代价是提交 CRLF 文件时 Git 不再帮你转成 LF，仓库里会出现混合行尾。要不要付这个代价，看仓库里是源码多还是快照多。

跨机器比一个文件的哈希，先问清楚比的是哪一层：工作副本、索引，还是对象库。要逐字节一致的文件，把 `-text` 写进 `.gitattributes`，让它跟着 commit 走；只是自己这台机器想少一次转换，改 `core.autocrlf` 就够了。
