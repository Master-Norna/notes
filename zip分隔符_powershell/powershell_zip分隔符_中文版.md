# Compress-Archive 5.1：zip 条目分隔符用反斜杠，Windows 解着没事、Linux 解出带字面 `\` 的文件名

Windows 上打的 zip 包发到 Linux 解压，出来的不是一个目录树，是一堆名字里带 `\` 的文件：`sub\a.txt` 变成一个文件名里含反斜杠的单文件，而不是 `sub/` 目录里的 `a.txt`。不是传输坏了，也不是解压工具的问题，是包本身——Windows PowerShell 5.1 的 Compress-Archive 把条目分隔符写成 `\`，而 ZIP 规范用的是 `/`。Windows 的工具把 `\` 当分隔符吞掉，所以在 Windows 上解看着正常；Linux 的 unzip、Python 的 zipfile、绝大多数跨平台工具把 `\` 当普通字符，目录树就丢了。

本机实测（5.1.26100.10248 与 7.6.11，Linux 侧用 WSL Ubuntu 22.04 的 Python 3.10.12）：5.1 打的包条目是 `sub\a.txt`，Linux 解出两个带字面反斜杠的文件名；7 打的包条目是 `sub/a.txt`，两边都正常成树。换句话说，同一条打包命令，只换 PowerShell 的版本，产出的 zip 到了 Linux 上命运就不同。

## 先复现

探针 [probe-carch.ps1](probe-carch.ps1)（两壳建目录树→打包→列条目）、[probe-wsl-zip.py](probe-wsl-zip.py)（Linux 侧列条目并解压）、[probe-expand.ps1](probe-expand.ps1)（Windows 侧 Expand-Archive 回解）、[probe-zip-extra.ps1](probe-zip-extra.ps1)（tar 列条目 + 两壳 Expand-Archive 对称性）。

5.1 的 Compress-Archive 列条目：

```text
ENTRY=[sub\a.txt] backslash=True
ENTRY=[sub\nested\b.txt] backslash=True
```

7 的同一命令：

```text
ENTRY=[sub/a.txt] backslash=False
ENTRY=[sub/nested/b.txt] backslash=False
```

Linux（WSL）里解 5.1 的包，Python zipfile 看到的：

```text
namelist: ['sub\\a.txt', 'sub\\nested\\b.txt']
ON-DISK: /sub\a.txt
ON-DISK: /sub\nested\b.txt
```

namelist 里就是反斜杠，extractall 落盘是两个文件名带字面 `\` 的文件——`sub/`、`nested/` 目录根本不存在。解 7 的包则正常成 `sub/a.txt`、`sub/nested/b.txt` 的树。

## ZIP 规范用正斜杠

ZIP 格式（PKWARE 的 .ZIP 规范，APPNOTE）里，条目路径用正斜杠 `/` 作分隔符，这一点规范写得不含糊。原因也直白：条目名是一段要跨平台共享的字节，正斜杠是 UNIX、Windows、macOS 各家的工具都认的那一个；反斜杠是 Windows 文件系统的私事，别的系统不拿它当分隔符。一个设计上就要跨系统流转的归档格式，若用了某一家的私有分隔符，到了别家就只能被当普通字符。按规范实现的工具——Info-ZIP 的 unzip、Python 的 zipfile、Linux/macOS 上多数解压程序——都按 `/` 解析路径，遇到 `\` 就当它是文件名的一部分。

Windows PowerShell 5.1 的 Compress-Archive 不这么干，它按系统路径分隔符 `\` 写条目。这被报为不合规（MicrosoftDocs/PowerShell-Docs [#4975](https://github.com/MicrosoftDocs/PowerShell-Docs/issues/4975)，「Compress-Archive path separator does not follow standard」，2019-10）。PowerShell 7 重写了压缩管线，条目用 `/`，合规。

## 为什么 Windows 没事、Linux 炸

缺陷在写入侧，容错在解压侧，两件事要分开看。

写入侧只有 5.1 的 Compress-Archive 不合规（写 `\`），7 重写后写 `/`。解压侧则反过来——Windows 上几乎所有工具都把 `\` 当分隔符，于是自己打的不合规条目被自己消化掉。实测两个壳的 Expand-Archive 解同一个 5.1 的包，都能恢复出完整目录树：

```text
# 5.1 与 7 的 Expand-Archive 解 5.1 的包，落盘都是：
\sub
\sub\nested
\sub\a.txt
\sub\nested\b.txt
```

`sub\nested\b.txt` 是一个真目录树里的文件（`sub/` → `nested/` → `b.txt`），不是一个名字带反斜杠的单文件。这就是问题在开发时不被发现的原因：同一台 Windows 上压缩、解压，一切正常，跟用哪个壳无关——容错是 Windows/.NET 解压层给的，不是 Compress-Archive 给的。

包一出 Windows 就换了规则。Linux 的 unzip、Python 的 zipfile 都按规范的 `/` 解析条目名，`\` 只是普通字符——`sub\a.txt` 成了一个名字带反斜杠的文件，不是 `sub` 目录里的 `a.txt`。目录树整个丢失，脚本里按 `sub/a.txt` 找文件的地方全部落空。

![5.1 与 7 写进包的条目名只差一个分隔符字节：sub\a.txt 与 sub/a.txt。同一个 5.1 的包送到两处解压：Windows 上 Expand-Archive 把 \ 当分隔符，目录树完整恢复；Linux 上 unzip、zipfile 把 \ 当普通字符，解出两个名字带反斜杠的平铺文件，sub/ 目录不存在。](assets/fig1_two_fates.png)

还有个会骗人的地方：`tar.exe -tf` 列 5.1 的包，条目显示成 `sub/a.txt`、`sub/nested/b.txt`，看着合规。那是 bsdtar 读取时把 `\` 当了分隔符、显示时归一成正斜杠，存进包里的字节仍是 `\`。别拿 `tar -tf` 当合规判据，以 Linux 侧 zipfile 读到的 namelist 为准。

哪些工具写的条目合规，实测对照：

| 工具 | 条目分隔符 |
| --- | --- |
| Compress-Archive（5.1） | `\`（不合规） |
| Compress-Archive（7） | `/` |
| tar.exe（system32 自带，bsdtar） | `/` |
| Python shutil.make_archive / zipfile | `/` |

## 谁会被咬到

最典型的是在 Windows 上打包、发到 Linux 上消费的链路：CI 脚本用 5.1 的 Compress-Archive 打构建产物、部署包、上传件，产物传到 Linux 服务器或容器里解压，出来的是一堆名字带 `\` 的平铺文件，按目录找文件的脚本全部落空。Docker 构建上下文、跨机分发、给只用 Linux 的同事发包，都算。

举一个常见的：CI 在 Windows runner 上用 5.1 的 Compress-Archive 把构建产物打成 zip、当 artifact 上传；部署脚本在 Linux 容器里解开后按 `dist/app.jar` 找文件，结果解出来是个名叫 `dist\app.jar` 的单文件，`dist/` 目录根本不存在，部署失败。整条链上没有任何一步报错——zip 打得「成功」、解得也「成功」，坏的是目录结构，要等脚本找不到文件才暴露。

反过来，包从头到尾只在 Windows 上流转（自己压、自己解、或发给也用 Windows 的人），就碰不到——Windows 解压层会把不合规条目消化掉。所以这个坑平时不显形，专挑跨系统的那一刻炸；也因此在 Windows 上怎么测都测不出来，只有真发到 Linux 才看得见。

## 怎么修与自查

要把包从 Windows 发给 Linux/服务器，别用 5.1 的 Compress-Archive。三个替代都实测写 `/`：

- PowerShell 7 的 Compress-Archive（同一命令，条目已是 `/`）。
- 系统自带的 `tar.exe`：`tar.exe -a -cf out.zip sub`（bsdtar，`-a` 按扩展名定格式）。
- Python：`shutil.make_archive("out", "zip", root_dir, "sub")`。

换成这三个都不用担心合规了反而在 Windows 上解不开：`/` 是 ZIP 规范的分隔符，Windows 的解压层同样认——7 打的包在 Windows 上 Expand-Archive 解出来是正常目录树（实测）。正斜杠跨平台通用、没有副作用；要避开的只是 5.1 那一个反斜杠。

已经打了 5.1 的包、来不及重打，发出去之前先自查：列条目、搜反斜杠。

```powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [System.IO.Compression.ZipFile]::OpenRead("out.zip")
$bad = $z.Entries | Where-Object { $_.FullName.Contains('\') }
$z.Dispose()
if ($bad) { "有 $($bad.Count) 个条目用反斜杠分隔" } else { "条目合规" }
```

有命中就换上面任一工具重打，别指望解压端容错——Linux 上多数工具不容错。

包要到 Linux 上查，一条 Python 就够：

```text
python -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); print([n for n in z.namelist() if chr(92) in n])" out.zip
```

打出空列表 `[]` 就是合规；打出带 `\` 的条目名就是 5.1 打的。在 Linux 侧验比 Windows 侧更贴近真实消费环境——你担心的是 Linux 解出来什么样，就在 Linux 上验，别在 Windows 上验完就当数（Windows 的解压层会容错，验了也白验）。

## 判据

ZIP 规范的条目路径用 `/`，**Windows PowerShell 5.1 的 Compress-Archive 写的是 `\`**：Windows 工具把自己打的不合规条目消化掉，同机压缩解压看不出问题，包到 Linux 就解出一堆名字带字面 `\` 的文件、目录树全丢。跨系统发包用 7 的 Compress-Archive、tar.exe 或 Python zipfile，三者都写合规的 `/`（实测）。已打了 5.1 的包，发出去之前先列条目搜 `\`。

---

环境与复现：Windows build 26300.10251；Windows PowerShell 5.1.26100.10248、PowerShell 7.6.11；WSL Ubuntu 22.04.5（Python 3.10.12）；探针脚本与本文同目录。来源：MicrosoftDocs/PowerShell-Docs [#4975](https://github.com/MicrosoftDocs/PowerShell-Docs/issues/4975)（Compress-Archive path separator does not follow standard），github.com，2026-12-18 访问；ZIP 规范：PKWARE [.ZIP File Specification (APPNOTE)](https://pkwaredownloads.blob.core.windows.net/pem/APPNOTE.txt)。