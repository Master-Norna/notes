# zip extraction garbles the filenames: the same archive extracts to different names in Explorer and in Python

A zip containing one file named "中文文件" extracts correctly in Explorer on Chinese Windows. Hand the same archive to Python's `zipfile` and the name landing on disk becomes "╓╨╬─╬─╝■". Conversely, a UTF-8-named archive built on a Mac or a Linux machine, extracted in Explorer, yields "涓枃鏂囦欢" — nobody ever wrote that string; it is what UTF-8 bytes look like when they are read as GBK. Neither case means the archive is damaged: the encoding of zip filenames was never unified. The spec pins down only half of it, and every tool fills in the other half its own way. This article extracts one batch of archives with five tools and measures, once and for all, which encoding each tool actually uses and how to fix the garbling.

## The spec only covers half of it

The filename encoding of a zip is written in a 16-bit general purpose flag inside the archive. [PKWARE's APPNOTE](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) says of bit 11 (the Language encoding flag, EFS): "If this bit is set, the filename and comment fields for this file MUST be encoded using UTF-8." In other words, **a filename with bit 11 set is UTF-8** — that half is a hard rule.

For the unset half the spec mandates no encoding. When the zip format was born, IBM PCs used the CP437 code page, and CP437 later became the de facto default for "no flag bit." Tools on Chinese Windows each went their own way: some decode by the system code page (GBK on a Chinese system), some by UTF-8, some strictly by the spec with CP437. The same byte sequence, three decoding tables, three names.

## Build three archives, measure five tools

Building the archives needs no packing software: hand-write the zip byte by byte with the Python standard library, so the filename encoding and the flag bit are fully under control (the complete script is `probe-zip-build.py` in this directory). The name is always "中文文件.txt" and the content is always the same 8 bytes; the three archives differ only in filename encoding and flag bit:

```python
# The whole difference between the three archives lives in these three lines
# (the full make_zip implementation is in probe-zip-build.py)
make_zip('gbk-noflag.zip',  '中文文件.txt', data, 'gbk',   False)  # GBK bytes, no flag
make_zip('utf8-flag.zip',   '中文文件.txt', data, 'utf-8', True)   # UTF-8 bytes, bit 11 set
make_zip('utf8-noflag.zip', '中文文件.txt', data, 'utf-8', False)  # UTF-8 bytes, no flag
```

The filename bytes and flag bits measured in the local headers (`d6d0…` is the GBK encoding of 中文文件, `e4b8ad…` its UTF-8 encoding):

| Archive | Filename bytes | Flag |
| --- | --- | --- |
| gbk-noflag | `d6 d0 ce c4 ce c4 bc fe` | `0x0000` |
| utf8-flag | `e4 b8 ad e6 96 87 e6 96 87 e4 bb b6` | `0x0800` |
| utf8-noflag | `e4 b8 ad e6 96 87 e6 96 87 e4 bb b6` | `0x0000` |

Extraction goes through five entry points: Explorer (the shell COM `CopyHere`, the same zip namespace behind double-click and "Extract All"), the built-in `tar -xf` on Windows (libarchive), `Expand-Archive` under PowerShell 5.1 and under 7 (running on .NET Framework and .NET Core respectively), and Python 3.12's `zipfile`. The code points of every name that lands on disk are recorded one by one:

| Archive | Explorer | tar | Expand-Archive 5.1 | Expand-Archive 7 | Python zipfile |
| --- | --- | --- | --- | --- | --- |
| gbk-noflag | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✗ replacement chars (mostly U+FFFD, one U+013C) | ✗ ╓╨╬─╬─╝■ (CP437 reading GBK) |
| utf8-flag | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 | ✓ 中文文件 |
| utf8-noflag | ✗ 涓枃鏂囦欢 | ✗ 涓枃鏂囦欢 | ✗ 涓枃鏂囦欢 | ✓ 中文文件 | ✗ Σ╕¡µûçµûçΣ╗╢ (CP437 reading UTF-8) |

Three kinds of garbling, three origins:

- **╓╨╬─╬─╝■**: GBK bytes read as CP437. In CP437, `d6` is ╓, `d0` is ╨, and so on down the line. For flag-less filenames Python strictly follows the spec's default and uses CP437, so every archive built on a Chinese Windows machine looks like gibberish to it.
- **Σ╕¡µûçµûçΣ╗╢**: UTF-8 bytes read as CP437. The three bytes `e4 b8 ad` each map to one CP437 character. Some Linux tools that do not set the flag, and every program that reads flag-less filenames as CP437, produce this.
- **涓枃鏂囦欢**: UTF-8 bytes read as GBK. In GBK, `e4 b8` is "涓"; `ad e6` is one GBK double-byte (it lands in the private use area, code point U+E15F); and so on down the line. Explorer, tar and .NET Framework all decode this way — on a Chinese system they read flag-less names with system code page 936.

The archive with bit 11 set is decoded correctly by all five — the only row without a single ✗, and the only place where the spec actually does its job.

![The watershed of a zip filename: an entry is a run of bytes plus a 16-bit general purpose flag; read bit 11 (EFS) — set means the filename is UTF-8, the spec's only hard rule, and all five tools decode it correctly; unset means bare bytes with no mandated encoding, and three tables each decode by their own default: the system code page GBK (Explorer / tar / .NET Framework, i.e. PS 5.1), UTF-8 (.NET Core, i.e. PS 7 — undecodable bytes become U+FFFD), and CP437 (Python zipfile). In the matrix, the flag-less gbk-noflag and utf8-noflag take the right branch, and each family garbles in its own way.](assets/fig1_flag_branch.png)

## The same Expand-Archive, two versions fail in opposite directions

The most eye-catching column in the table is `Expand-Archive`: 5.1 decodes the GBK archive correctly and garbles the flag-less UTF-8 archive; 7 does exactly the opposite — a string of U+FFFD replacement characters for the GBK archive, and a correct name for the flag-less UTF-8 archive. The command never changed; the way it fails swapped.

The difference is in the runtime underneath: 5.1's `Expand-Archive` runs on .NET Framework, which decodes flag-less filenames with the system ANSI code page (GBK on a Chinese system); 7 runs on .NET Core, which switched to UTF-8 and turns every undecodable byte into U+FFFD. So the same GBK archive turns every Chinese character into a replacement character under 7, and the same flag-less UTF-8 archive turns into "涓枃鏂囦欢" under 5.1. When writing a script to batch-extract archives, this deserves more caution than Explorer: same machine, same command, a different PowerShell version, and the names on disk garble in a different way.

## Read the flag bit first, then decide what to do

When you get an archive of unknown origin, the first step is not to extract — it is to read the flag bit. One line is enough:

```python
import zipfile
zf = zipfile.ZipFile('mystery.zip')
for zi in zf.infolist():
    print(hex(zi.flag_bits), zi.filename)
```

If `flag_bits` carries `0x800`, the filename is UTF-8; every tool that honors the flag decodes it correctly, and there is nothing to do. Without `0x800`, the filename is bare bytes and the encoding has to be guessed one layer deeper: either GBK (common for archives built on Chinese Windows) or UTF-8 (Mac and most Linux tools). The guessing is simple too — decode the name once per candidate encoding and see which one looks like human language.

## How to fix garbled names

If the names have already landed on disk garbled and you would rather not re-extract, you can encode them back in Python. The direction depends on which path produced the garbling; of the three paths, measurement shows only one is a dead end:

```python
# CP437 garbling (Python reading a flag-less archive) → original encoding
'╓╨╬─╬─╝■.txt'.encode('cp437').decode('gbk')    # → 中文文件.txt, verified to restore
'Σ╕¡µûçµûçΣ╗╢.txt'.encode('cp437').decode('utf-8')  # → 中文文件.txt, verified to restore
# GBK garbling (涓枃鏂囦欢) → original encoding: this path is closed
'涓枃鏂囦欢.txt'.encode('gbk').decode('utf-8')   # UnicodeEncodeError: U+E15F will not encode to GBK
```

The first two were verified to restore successfully: CP437 is a single-byte encoding, so every garbled character encodes back to exactly one byte, the byte stream is recovered intact, and decoding it with the true encoding (GBK or UTF-8) gives the original name back. The third is closed, because the GBK encode/decode tables are asymmetric: the U+E15F inside "涓枃鏂囦欢" is what GBK decoding maps the two bytes `ad e6` to — a private use area character — and private use characters have no reverse mapping, so `encode('gbk')` raises `UnicodeEncodeError` outright; forcing it with `errors='replace'` turns that position into `?` (byte `3f`) and the name is still broken. So for the "UTF-8 archive garbled by a GBK tool" case, no encoding conversion can repair it; the reliable fix is to re-extract with a tool that honors UTF-8 — PS7's `Expand-Archive` on utf8-noflag in the table above is exactly that — or to bypass the filesystem entirely and read the zip entry names in-process with the correct encoding.

The packing side has one ready-made safe path: Python's `zipfile` automatically sets bit 11 when it writes non-ASCII filenames (verified: a package from `writestr('中文文件.txt', …)` comes out with `flag_bits = 0x800` and standard UTF-8 bytes). Such an archive garbles in none of the five tools tested here. Worth knowing when producing archives in batch from a script.

## The rule

The encoding of a zip filename is not in the filename; it is in a flag bit in the header and in each tool's own decoding table: bit 11 set means UTF-8, honored across the industry; unset means every family decodes its own way — Explorer, tar and .NET Framework by the system code page, .NET Core by UTF-8, Python by the spec's CP437 default. So when names come out garbled, do not suspect the archive first: read the flag bit, see which table the tool in your hand decodes by, and the garbling has exactly one possible origin — the fix and the re-extraction path follow from that.

---

Environment and reproduction: Windows build 26300.10251, PowerShell 5.1.26100.10248 / 7.6.11, Python 3.12.14, system code page 936; `tar` is `C:\WINDOWS\system32\tar.exe` (bsdtar 3.8.9 / libarchive 3.8.9). 7-Zip and WinRAR are not installed on this machine and were not tested. Scripts: `probe-zip-build.py` (builds the three archives), `probe-zip-extract.ps1` (Explorer / tar / Expand-Archive, run under both 5.1 and 7), `probe-zip-python.py` (the Python column and the repair directions).