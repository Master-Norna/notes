# Python csv 模块：不写 `newline=''`，Windows 上每行结尾变 `\r\r\n`，读回 3 行成 6 行

Windows 上导出的 CSV，用文本编辑器打开，每两行数据中间夹着一个空行；用代码读回来，行与行之间多出空行。不是数据多了一份，是 Python 的 csv 模块把每行结尾写成 `\r\n`，而 Windows 的文本层又把其中的 `\n` 翻成 `\r\n`，结尾就成了 `\r\r\n`——读回时多出的那个 `\r` 被当成一行，3 行数据变 6 行。写进去的字节多了，读回来的行也多了，而数据本身一个字没变——这也是它容易被误判成「csv 解析器有 bug」的原因。

本机实测（Windows 11，Python 3.12.14；WSL Ubuntu 22.04 的 Python 3.10.12 作对照）：同一段代码在 Windows 上每行落 `\r\r\n`、在 Linux 上落 `\r\n`，读回行数一边 6、一边 3。这个坑只在 Windows 上炸，同一份代码在 Linux/macOS 跑得好好的——所以常在搬到 Windows、或换了台 Windows 机器报 bug 时才被发现。它不抛异常、不报错，写的时候一切正常，坏的是文件字节，要等读回来才显形。

## 先复现

探针 [probe-csv.py](probe-csv.py)，Windows python 与 WSL python3 各跑一遍；pandas 与 `lineterminator` 的对照另见 [probe-csv-pandas.py](probe-csv-pandas.py)、[probe-csv-lt.py](probe-csv-lt.py)。写同样三行（`name,note` 表头加两行数据），一次开文件带 `newline=''`、一次不带：

```text
# Windows 3.12.14
case1 newline='' bytes: b'name,note\r\nalice,"x,y"\r\nbob,"q""z"\r\n'
case2 no-newline bytes: b'name,note\r\r\nalice,"x,y"\r\r\nbob,"q""z"\r\r\n'
case3 readback rows: [['name', 'note'], [], ['alice', 'x,y'], [], ['bob', 'q"z'], []]
case3 row count: 6
```

case1 是正确写法（`open(path, 'w', newline='')`），每行结尾 `\r\n`，字节干净。case2 不写 `newline=''`，每行结尾成了 `\r\r\n`，多一个 `\r`。case3 把 case2 的文件用 csv.reader 读回：6 行，中间夹着 3 个空列表 `[]`——写进去 3 行，读出来 6 行。跑法：

```text
python probe-csv.py              # Windows
python3 probe-csv.py             # WSL / Linux，对照
```

## 症状随读法而变

同一个坏文件，不同读法看到的东西不一样（都实测）。这一点要紧：它解释了为什么有人报了 bug、有人却复现不出来。

| 读法 | 坏文件（`\r\r\n`）读到 | 说明 |
| --- | --- | --- |
| `csv.reader` | 6 行，夹 3 个 `[]` | 空行显形，行数翻倍 |
| `csv.DictReader` | 2 行 | 空行被吞，行数看着是对的 |
| `pandas.read_csv` | 2 行（shape `(2,2)`） | 同上，空行被跳过 |
| 原始字节 / 逐行 split | 每行尾 `\r\r\n`，按 CRLF 切完每行还带个 `\r` | 字节层就是坏的 |

DictReader 和 pandas 把空行跳过了，数据行数看着正确——用这两条路的人可能根本察觉不到文件坏了。但字节仍然是 `\r\r\n`，不是标准 CSV（RFC 4180 规定的行结束符是 CRLF，不是 CRLFCRLF）；换一个用 csv.reader 的同事、换一个严格一点的解析器，空行就全冒出来。所以 DictReader 没报错，不等于文件是好的。

这个 bug 的显隐取决于用什么读：低层的 csv.reader 把空行摆出来，高层的 DictReader、pandas 把它们咽下去。数据管道里读写两端用的库不一样，同一份坏文件可能在一端炸、在另一端相安无事——排查时容易互相怀疑对方，其实字节早就坏了。

## 多出来的 `\r` 从哪来

两层各管一段，叠在一起：

- csv 模块的行结束符写死是 `\r\n`（CSV 的惯例，RFC 4180 规定的也是 CRLF），csv.writer 每行后面都跟 `\r\n`。
- Python 的文本模式文件对象在写的时候默认做换行翻译：`\n` → `os.linesep`，Windows 上是 `\r\n`。于是 csv 已经写好的 `\r\n` 里那个 `\n` 又被翻成 `\r\n`，`\r\n` 就成了 `\r\r\n`。

![写侧两层叠加：csv.writer 每行写 \r\n 结尾，Windows 文本层把其中的 \n 再翻成 \r\n，落盘成了 \r\r\n，每行多一个 \r；csv.reader 读回 6 行、中间夹 3 个空行，DictReader 和 pandas 把空行吞掉、读成 2 行。Linux 泳道里 os.linesep 是 \n、文本层不翻译，字节与带 newline='' 时完全相同，读回 3 行。](assets/fig1_byte_layers.png)

读回是镜像。文件里是 `行1\r\r\n行2\r\r\n`，csv.reader 按 `\r\n` 或 `\r` 断行，`\r\r\n` 就被拆成「一行数据 + 一个空行」。探针 case8 把字节摊开看最直观：

```text
case8 raw repr: b'name,note\r\r\nalice,"x,y"\r\r\nbob,"q""z"\r\r\n'
case8 split on CRLF count: 4 ["'name,note\\r'", "'alice,\"x,y\"\\r'", "'bob,\"q\"\"z\"\\r'", "''"]
```

按 CRLF 切完，每一行末尾都还挂着一个 `\r`，最后多出一个空串——这就是 csv.reader 那些 `[]` 的来源。

Linux 上 `os.linesep` 是 `\n`，文本模式不翻译 `\n`，csv 写的 `\r\n` 原样落盘——两种写法字节完全相同（实测 WSL 上 case1 与 case2 一模一样），读回都是 3 行。**这个坑只在 Windows 上成立**，根因是 Windows 文本层的换行翻译，不是 csv 模块在 Linux 上改了行为。

文本层为什么默认要翻译：这是 Python 早年为兼容把文件当纯文本行处理的老程序留的行为——写的时候把 `\n` 统一翻成当前平台的行结束符，读的时候再翻回来，好让同一段代码在不同平台读写文本都不出错。对普通文本这很省心，对 csv 这种**自己掌管行结束符**的格式就成了叠加：csv 已经按标准写了 `\r\n`，文本层不知道、又把里面的 `\n` 翻一遍。`newline=''` 就是告诉文本层：这文件我自治，别碰换行。

## 怎么修与自查

修是一个参数：开文件时写 `newline=''`。

```python
import csv
with open("out.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["name", "note"])
    writer.writerow(["alice", "x,y"])
```

Python 文档 csv 模块一节明文写着：「If csvfile is a file object, it should be opened with `newline=''`」，原因正是上面那层翻译——`newline=''` 告诉文本层别动换行，csv 自己的 `\r\n` 才能原样落盘。读的一侧文档同样要求 `newline=''`，让 csv.reader 直接看原始字节、自己处理行结束符。本文测的内嵌 `\n` 字段两种开法都读得对，但读侧统一带 `newline=''` 是文档要求，不必去赌哪种字段不出事。

有人会想靠改 `lineterminator` 绕开——实测把 `lineterminator` 设成 `\n`、又不开 `newline=''`，Windows 上碰巧落 `\r\n`（csv 写 `\n`、文本层再翻成 `\r\n`），看着对了，其实是靠文本层翻译撞出来的巧合，换个平台、换个写法就翻车；`lineterminator='\n'` 配上 `newline=''` 又落成裸 `\n`，不符合 CSV 惯例。正路只有一个：行结束符交给 csv 默认的 `\r\n`，开文件带 `newline=''`。

自查两条。写完后看字节：`open(path, 'rb').read()`，行尾出现 `\r\r\n` 就是漏了 `newline=''`。或者数行数：csv.reader 读回的行数比写的多、多出来的是空列表 `[]`，就是同一个病。存量文件要批量排查，扫一遍每个 CSV 的字节即可：

```python
import glob
for p in glob.glob("*.csv"):
    with open(p, "rb") as f:
        if b"\r\r\n" in f.read():
            print("bad:", p)
```

已经打坏的文件也能修：用 csv.reader 读进来、跳过空行、再带 `newline=''` 写回去，行结束符就干净了。

```python
import csv
with open("bad.csv", "r", newline="", encoding="utf-8") as fin, \
     open("good.csv", "w", newline="", encoding="utf-8") as fout:
    w = csv.writer(fout)
    for row in csv.reader(fin):
        if row:                      # 跳过坏文件里的空行
            w.writerow(row)
```

读侧带 `newline=''` 时 csv.reader 把 `\r\r\n` 拆出的空行还原成 `[]`，`if row` 正好把它们滤掉；写侧带 `newline=''` 则保证不再叠加。修完再用上面的字节自查扫一遍，确认没有 `\r\r\n` 残留。

## 判据

Python 的 csv 模块自带 `\r\n` 行结束符，Windows 文本层默认再把 `\n` 翻成 `\r\n`，两者叠加使每行结尾成 `\r\r\n`、读回夹空行；**写和读都要 `open(..., newline='')`**，Linux 上没有这层翻译所以看不出来。症状的显隐随读法变：csv.reader 让空行显形，DictReader、pandas 会把它们吞掉、行数看着正常，但字节仍是坏的非标准 CSV。这不是 csv 模块的 bug，是文本层换行翻译与 CSV 自带行结束符的叠加——文档要求开文件就带 `newline=''`，照做即可。一句话：写 CSV 开文件必带 `newline=''`，这是文档的硬性要求。

---

环境与复现：Windows build 26300.10251；Python 3.12.14（Windows）与 3.10.12（WSL Ubuntu 22.04.5）；pandas 3.1.0；探针脚本与本文同目录，两平台各跑一遍。来源：Python 文档 [csv — CSV File Reading and Writing](https://docs.python.org/3/library/csv.html)（「If csvfile is a file object, it should be opened with newline=''」），docs.python.org，2026-12-18 访问。