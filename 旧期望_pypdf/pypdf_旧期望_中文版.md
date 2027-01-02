# pypdf 的字面串转义：按规范改对之后，红的是旧期望

测试套件里有一条联网用例读 `tika-935996.pdf` 的元数据，断言写着 `/Creator` 是 `C:\DEB\6338`、`/Title` 是 `C:\DEB\6338-6R.PDF`。文件里的字面串是 `(C:\DEB\6338)` 和 `(C:\DEB\6338-6R.PDF)`，各只有一个反斜杠；断言里那两个值是旧解析器留下的读法。[#4772](https://github.com/py-pdf/pypdf/pull/4772) 按 ISO 32000-1:2008 的转义规则改了 `read_string_from_stream()`，head `b2786436` 读出的两个值是 `C:DEBł8` 和 `C:DEBł8-6R.PDF`。2027-01-01 的 CI 里，windows、macOS、Python 3.14 三个 job 同时红在 `test_get_metadata[tika-935996.pdf]` 上，差别就在这两条断言。

## 规范里的两句话

ISO 32000-1:2008 的 7.3.4.2 对字面串（literal string）的转义有两条规则：八进制转义是一至三位数字，"high-order overflow shall be ignored"；反斜杠之后不是 Table 3 里的字符时，"the REVERSE SOLIDUS shall be ignored"。

Table 3 里列得出的转义只有 `\n`、`\r`、`\t`、`\b`、`\f`、`\(`、`\)`、`\\` 与一到三位八进制数字；别的字符前面出现反斜杠时，规则要求删掉反斜杠、留下字符本身。base 的 `__ESCAPE_DICT__` 除了这些还多了 `\/`、`\ `、`\%`、`\<`、`\>`、`\[`、`\]`、`\#`、`\_`、`\&`、`\$` 十一项，值与字符本身相同；真正让结果偏离规范的是没有表项的字符，以及大于 255 的八进制。

base `16acf041` 的注释照抄了第一句，实现走的是另一条路。`\633` 这样的三位八进制先算成 411，大于 255 时走 `txt.append(__BACKSLASH_CODE__)` 再 `seek` 回起点（`pypdf/generic/_utils.py:113-118`），把反斜杠和三位数字当普通字符重新读一遍；未知转义先 `logger_warning` 再补一个反斜杠（`_utils.py:130-135`）。两条路都把规范要求忽略的东西留在了结果里。按规范，0o633 是 6×64 + 3×8 + 3 = 411，二进制 `0b110011011` 去掉高位的 1 剩 0x9B；这才叫「高位溢出被忽略」。

| 字面串 | base `16acf041` | head `b2786436` |
| --- | --- | --- |
| `(\400)` | `\400` | `\x00` |
| `(A\777B)` | `A\777B` | `A\xffB` |
| `(\4010)` | `\4010` | `\x010` |
| `(\h)` | `\h` | `h` |
| `(\8)` | `\8` | `8` |

## 一条期望是怎么钉死的

`test_get_metadata` 带 `@pytest.mark.enable_socket`，样例 PDF 从 GitHub 附件地址下载，断言用整份元数据字典做相等比较。用例期望里的 `C:\DEB\6338` 是改动之前在这份文件上量出来的读数，写进期望以后就一直替旧实现守着门。

2027-01-01 08:55Z，Stefan 在 PR 下[要一份真实 PDF 文件和复现代码](https://github.com/py-pdf/pypdf/pull/4772#issuecomment-8277421126)。09:27Z 作者回：没有真实文件，这一条是拿代码注释对着 ISO 32000-1:2008 7.3.4.2 审计出来的规范修复，并贴了合成的复现；09:43Z Stefan 说，新测试已经在失败，这样一来就有了一份可以观察的真实 PDF，同时提醒规范引用要写上 ISO 编号和版本。作者在 `fac790b9` 里把注释从旧的「PDF reference 7.3.4.2」改成了「ISO 32000-1:2008, 7.3.4.2」。

改对之后，`\D`、`\E` 前面的反斜杠被忽略，`\633` 取低 8 位得 0x9B，在 PDFDocEncoding 里是 `ł`。于是 `/Creator` 成了 `C:DEBł8`，`/Title` 成了 `C:DEBł8-6R.PDF`。CI 日志里的失败是这个样子：

```text
FAILED tests/test_workflows.py::test_get_metadata[...-tika-935996.pdf-expected_metadata0]
AssertionError: assert {'/Creator': 'C:\\DEB\\6338', ...} == {'/Creator': 'C:DEBł8', ...}
```

windows 1 failed、macOS 1 failed、3.14 1 failed，三条都落在同一个用例上，其余 pytest job 被 fail-fast 取消；离线跑 `-m "not enable_socket"` 碰不到它。这组用例读的是一份真实文件，这一步红得有用：它把「规范怎么说」和「这份文件实际怎么读」摆到了同一处。

base 里原有的六个 `read_string_from_stream` 测试（`exception`、`not_in_escapedict_no_digit`、两个换行续行、两个八进制）没有一条断言溢出或未知转义的结果；`not_in_escapedict_no_digit` 只是拿 `x\y` 当「流到结尾抛 `PdfStreamError`」的引子。旧读法在单元测试里没有守卫，只在联网的 tika 元数据上落下了一句期望。这次 PR 前后共 3 个文件、+49/−30。

## 判哪边错

按 7.3.4.2 算，head 是对的。拿另外两个读者对照确认：MuPDF（`fitz`）读同一文件给出 `creator: C:DEBł8`、`title: C:DEBł8-6R.PDF`，与 head 一字不差；pdfminer 读到 `\633` 直接抛 `AssertionError: Invalid octal b'633' (411)`，它不接受大于 255 的八进制值。断言里的那两个反斜杠是旧实现的化石。

也可以只留八进制那一半、撤掉未知转义的改动。作者提过这个收窄选项；那样 tika 会被读成 `C:\DEBł8`，`\D`、`\E` 前的反斜杠保留着，与 7.3.4.2 还是不合，也和 MuPDF 对不上。这份文件同时踩了两条规则，改一半不能让它变绿。

base 的写法看着像有意的宽恕：遇到不认识的转义，把反斜杠连同后面的字符原样留下，再发一条 warning，让老文档尽量按原样出来。可 `\633` 是合法的三位八进制，不在「不认识」之列；把它退回成字面量，等于让 `C:\DEB\6338` 这样的串照 Windows 路径的样子读出来。规范没有给这种宽恕留位置。

2027-01-02 的 `b2786436` 更新了 `tests/test_workflows.py` 里的这两条期望，并在旁边补了注释：`\D` 被忽略，`\633` 高位溢出被忽略后是 0x9B。同一天的新提交还在等 CI 批准（`action_required`），没有重跑。2027-01-01 09:24Z 的[行内评论](https://github.com/py-pdf/pypdf/pull/4772#discussion_r5115779806)指出的是同一件事：红的是旧期望。

## head 改了什么

`read_string_from_stream()` 的三处改动都对着那两条规则：

- 八进制收尾换成 `txt.append(int(tok, base=8) & 0xFF)`（`_utils.py:105`）。`\400` 是 NUL 字节，`\777` 是 0xFF。
- 不在表里的转义落到函数末尾的 `txt.append(ord(tok))`，只写字符本身。
- 反斜杠后紧跟 EOF 时抛 `PdfStreamError(STREAM_TRUNCATED_PREMATURELY)`。

`__ESCAPE_DICT__` 原来还收了 `\/`、`\ `、`\%` 这些标点项，这次删掉了：这些字符不在 Table 3 里，走「忽略反斜杠」得到的结果相同，那条 warning 也随之删掉。反斜杠后接换行的续行分支没有动。

新加的 `test_read_string_from_stream_escape_sequences` 是 11 组参数：4 组八进制（含 `\4010` 与 `\377`）、4 组未知转义、3 组既有转义对照。head 上 `tests/test_generic.py -k escape_sequences` 是 **11 passed**。

## 语料里变的是哪一半

比对的做法是在 head 的 `read_string_from_stream()` 外套一层：读之前记下流的位置，head 读完后回到起点用 base 的算法再读一遍，比较两边的 `original_bytes`。对 3,834 份 PDFBox 语料（8 MB 以下）每读一个字面串就比一次，102 份在读取或提取时抛错，跳过；13 份有读数差异，且 13 份全部属于未知转义那一半：`\'` 变 `'`、`\a74` 变 `a74`，以及去掉路径里的反斜杠。扫描走的是 `metadata`、`outline`、`get_fields`、逐页两种模式的 `extract_text()` 以及页面上的注释对象。

`\400`–`\777` 的溢出在语料里一次没有出现，所以这 13 份的差异与 `& 0xFF` 无关。`PDFBOX-1490-0.pdf` 的 `List of piece ID\'s` 变成 `List of piece ID's`；`PDFBOX-2806-1.pdf` 与 `PDFBOX-3940-0.pdf` 的元数据路径从 `C:\DATA\HT\HEAR\GI102395.WPD` 变成 `C:DATAHTHEARGI102395.WPD`，这两份是 13 份里差异落在元数据字段上的；MuPDF 对它们给出的也是没有反斜杠的写法。13 份里没有一份是改动后多出了反斜杠。

## 怎么复现

探针在两个工作树上分别跑：base 是 `wt/r14-base`（`16acf041`），head 是 `wt/r14-4772`（`b2786436`）。在 Note 仓库根目录：

```powershell
$base = 'D:\Open-sourse\pypdf\wt\r14-base'
$head = 'D:\Open-sourse\pypdf\wt\r14-4772'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B 旧期望_pypdf\probe_4772_escapes.py .yan\旧期望_pypdf\tika-935996.pdf
$env:PYTHONPATH = $head
python -B 旧期望_pypdf\probe_4772_escapes.py .yan\旧期望_pypdf\tika-935996.pdf
```

输出首行是实际 import 的 `pypdf/__init__.py`。base 上 `(\400)` 读成 `\400`、`Creator` 是 `C:\DEB\6338`；head 上读成 `\x00`、`Creator` 是 `C:DEBł8`。这份 1999 年由 Acrobat PDFWriter 3.02 写出的文件，同一份 `/Metadata` 在三个读者手里给出了三种待遇：base 留反斜杠，head 与 MuPDF 去反斜杠，pdfminer 在 `\633` 上报错。head 的测试命令：

```powershell
Set-Location $head
python -B -m pytest tests/test_generic.py -k escape_sequences -q -p no:cacheprovider -p no:pyvista
python -B -m pytest tests/test_workflows.py -k "test_get_metadata and tika-935996" -q -p no:cacheprovider -p no:pyvista
```

第一条 11 passed；第二条要联网取那份 PDF，head 上 1 passed。

上游：`py-pdf/pypdf`，[#4772](https://github.com/py-pdf/pypdf/pull/4772)，父提交 [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48)，当前 head [`b2786436`](https://github.com/py-pdf/pypdf/commit/b2786436ea7c33b707e1859e39fe7395efc69241)；PR open，尚无合并提交。
