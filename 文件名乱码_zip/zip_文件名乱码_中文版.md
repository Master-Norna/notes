# zip 解压乱码：同一个压缩包，资源管理器和 Python 解出不同的名字

一个名字是「中文文件」的 zip，在中文 Windows 的资源管理器里解出来是正常的；同一个包交给 Python 的 `zipfile`，落盘的名字就成了「╓╨╬─╬─╝■」。反过来，Mac 或 Linux 上打的 UTF-8 名压缩包，用资源管理器解压，文件名会变成「涓枃鏂囦欢」——这串字谁都没写过，它是 UTF-8 字节被当成 GBK 读出来的样子。两种乱码都不是压缩包坏了：zip 的文件名编码从来没有统一过，规范只规定了一半，剩下那一半每家工具自己填。本文用五个工具解同一批包，把各家实际按什么编码解、乱码怎么修，一次量清。

## 规范只规定了一半

zip 的文件名编码写在压缩文件里一个 16 位的通用标志位（general purpose flag）上。[PKWARE 的 APPNOTE](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) 对其中 bit 11（Language encoding flag，EFS）的规定是：「If this bit is set, the filename and comment fields for this file MUST be encoded using UTF-8.」也就是说，**置了 bit 11 的文件名一定是 UTF-8**，这一半是硬约定。

没置位的那一半，规范没有强制编码。zip 格式诞生时 IBM PC 用的是 CP437 代码页，后来 CP437 成了「无标志位」的事实默认；而中文 Windows 上的工具各走各的路：有的按系统代码页（中文系统即 GBK）解，有的按 UTF-8 解，有的严格按规范用 CP437 解。同一个字节序列，三种解法，三个名字。

## 造三个包，量五个工具

构造不依赖任何打包软件：用 Python 标准库按字节手工写 zip，文件名编码和标志位都完全可控（完整脚本见目录下 `probe-zip-build.py`）。名字统一取「中文文件.txt」，内容是固定的 8 字节，三个包只差文件名编码与标志位：

```python
# 三个包的差异全在这三行里（make_zip 的完整实现见 probe-zip-build.py）
make_zip('gbk-noflag.zip',  '中文文件.txt', data, 'gbk',   False)  # GBK 字节，无标志位
make_zip('utf8-flag.zip',   '中文文件.txt', data, 'utf-8', True)   # UTF-8 字节，置 bit 11
make_zip('utf8-noflag.zip', '中文文件.txt', data, 'utf-8', False)  # UTF-8 字节，无标志位
```

本地头里的文件名字节与标志位实测如下（`d6d0…` 是「中文文件」的 GBK 编码，`e4b8ad…` 是它的 UTF-8 编码）：

| 包 | 文件名字节 | 标志位 |
| --- | --- | --- |
| gbk-noflag | `d6 d0 ce c4 ce c4 bc fe` | `0x0000` |
| utf8-flag | `e4 b8 ad e6 96 87 e6 96 87 e4 bb b6` | `0x0800` |
| utf8-noflag | `e4 b8 ad e6 96 87 e6 96 87 e4 bb b6` | `0x0000` |

解压用五个入口：资源管理器（shell COM 的 `CopyHere`，与双击、「全部解压缩」走同一套 zip 命名空间）、Windows 自带的 `tar -xf`（libarchive）、PowerShell 5.1 与 7 各自的 `Expand-Archive`（分别跑在 .NET Framework 与 .NET Core 上）、Python 3.12 的 `zipfile`。落盘文件名的码点逐一记录，结果：

| 包 | 资源管理器 | tar | Expand-Archive 5.1 | Expand-Archive 7 | Python zipfile |
| --- | --- | --- | --- | --- | --- |
| gbk-noflag | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✗ 替换符串（U+FFFD 为主，夹一个 U+013C） | ✗ ╓╨╬─╬─╝■（CP437 解 GBK） |
| utf8-flag | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 |
| utf8-noflag | ✗ 涓枃鏂囦欢 | ✗ 涓枃鏂囦欢 | ✗ 涓枃鏂囦欢 | ✓ 中文文件 | ✗ Σ╕¡µûçµûçΣ╗╢（CP437 解 UTF-8） |

三种乱码，三种来历：

- **╓╨╬─╬─╝■**：GBK 字节按 CP437 解。`d6` 在 CP437 里是 ╓，`d0` 是 ╨，依次类推。Python 对无标志位文件名严格按规范的默认走 CP437，于是中文 Windows 上打的包在它眼里全是天书。
- **Σ╕¡µûçµûçΣ╗╢**：UTF-8 字节按 CP437 解。`e4 b8 ad` 三个字节各自对应一个 CP437 字符。Linux 上某些不打标志位的工具、以及一切按 CP437 读无标志位文件名的程序，都会得到这种。
- **涓枃鏂囦欢**：UTF-8 字节按 GBK 解。`e4 b8` 在 GBK 里是「涓」，`ad e6` 是一个 GBK 双字节（落在私用区，码点 U+E15F），后面依次。资源管理器、tar、.NET Framework 都是这么解的——中文系统上它们按系统代码页 936 读无标志位的名字。

置了 bit 11 的包五家全对——这是唯一一行没有 ✗ 的，也是规范真正起作用的地方。

![zip 文件名的分水岭：条目里是一串字节加一个 16 位通用标志位；读 bit 11（EFS）——置位则文件名是 UTF-8，是规范唯一的硬约定，五家工具全解对；未置位则是裸字节，规范不强制编码，三家各按各的默认表解：系统代码页 GBK（资源管理器 / tar / .NET Framework 即 PS 5.1）、UTF-8（.NET Core 即 PS 7，解不动的字节落 U+FFFD）、CP437（Python zipfile）。矩阵里未置位的 gbk-noflag 与 utf8-noflag 走右路，三家各乱各的。](assets/fig1_flag_branch.png)

## 同一个 Expand-Archive，两个版本坏得相反

表里最扎眼的是 `Expand-Archive` 这一列：5.1 解 GBK 包正常、解 UTF-8 无标志位包乱码；7 正好反过来，GBK 包出一串 U+FFFD 替换符、UTF-8 无标志位包正常。命令一个字没改，坏的方式却对调了。

差别在底下的运行时：5.1 的 `Expand-Archive` 跑在 .NET Framework 上，对无标志位文件名按系统 ANSI 代码页解（中文系统 = GBK）；7 跑在 .NET Core 上，改为按 UTF-8 解，解不动的字节一律落成 U+FFFD。于是同一个 GBK 包，在 7 里每个中文字都变成一个替换符；同一个 UTF-8 无标志位包，在 5.1 里变成「涓枃鏂囦欢」。写脚本批量解压时，这一点比资源管理器更值得提防：同一台机器、同一条命令，换个 PowerShell 版本，落盘的名字就换一种乱法。

## 先读标志位，再决定怎么处理

拿到一个来路不明的 zip，第一步不是解压，是读标志位。一行就够：

```python
import zipfile
zf = zipfile.ZipFile('mystery.zip')
for zi in zf.infolist():
    print(hex(zi.flag_bits), zi.filename)
```

`flag_bits` 带上 `0x800`，文件名就是 UTF-8，任何认标志位的工具解出来都对，不用管。没有 `0x800`，文件名是裸字节，得再猜一层编码：要么是 GBK（中文 Windows 上打的包常见这样），要么是 UTF-8（Mac 与多数 Linux 工具）。猜的方法也简单——把名字按候选编码各解一遍，看哪个像人话。

## 乱码怎么修

已经解出乱码文件名、又不想重解的，可以在 Python 里把名字编回去。方向取决于乱码是哪条路产生的，三条路实测只有一条走不通：

```python
# CP437 乱码（Python 解无标志位包）→ 原编码
'╓╨╬─╬─╝■.txt'.encode('cp437').decode('gbk')    # → 中文文件.txt，实测还原
'Σ╕¡µûçµûçΣ╗╢.txt'.encode('cp437').decode('utf-8')  # → 中文文件.txt，实测还原
# GBK 乱码（涓枃鏂囦欢）→ 原编码：这条路不通
'涓枃鏂囦欢.txt'.encode('gbk').decode('utf-8')   # UnicodeEncodeError：U+E15F 编不回 GBK
```

前两条实测还原成功：CP437 是单字节编码，每个乱码字符都能唯一编回一个字节，字节流原样找回，再按真正的编码（GBK 或 UTF-8）解即可。第三条不通，原因在 GBK 的编解码表不对称：「涓枃鏂囦欢」里那个 U+E15F 是 GBK 解码时把 `ad e6` 两个字节映射进私用区的产物，私用区字符没有反向映射，`encode('gbk')` 直接抛 `UnicodeEncodeError`；用 `errors='replace'` 强编，那个位置会变成 `?`（字节 `3f`），名字照样残缺。所以「UTF-8 包被 GBK 工具解乱」这一种，靠编码转换修不回来，可靠的办法是换认 UTF-8 的工具重解——上表里 PS7 的 `Expand-Archive` 对 utf8-noflag 就是对的——或者干脆绕开文件系统，在程序里直接按正确编码读 zip 条目名。

打包一侧倒是有一条现成的安全路：Python 的 `zipfile` 写非 ASCII 文件名时自动置 bit 11（实测 `writestr('中文文件.txt', …)` 出来的包 `flag_bits = 0x800`，字节是标准 UTF-8），这种包在本文测的五家工具里都不会乱。用脚本批量产包时，这一点值得知道。

## 判据

zip 文件名的编码不在文件名里，在头部一个标志位和每家工具自己的解码表里：bit 11 置位就是 UTF-8，全行业认；没置位就是各解各的——资源管理器、tar、.NET Framework 按系统代码页，.NET Core 按 UTF-8，Python 按规范的默认 CP437。所以遇到乱码，先别怀疑压缩包：读一下标志位，看清手里这个工具按哪张表解，乱码的来历就只有一种可能，修法和重解路径也就跟着定了。

---

环境与复现：Windows build 26300.10251，PowerShell 5.1.26100.10248 / 7.6.11，Python 3.12.14，系统代码页 936；`tar` 为 `C:\WINDOWS\system32\tar.exe`（bsdtar 3.8.9 / libarchive 3.8.9）。7-Zip 与 WinRAR 本机未装，未测。构造与解压脚本：`probe-zip-build.py`（造三个包）、`probe-zip-extract.ps1`（资源管理器 / tar / Expand-Archive，5.1 与 7 各跑一遍）、`probe-zip-python.py`（Python 列与修复方向），跑法写在脚本头部注释里。