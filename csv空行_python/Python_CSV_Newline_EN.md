# Python's csv module: without `newline=''`, every line ends with `\r\r\n` on Windows, and 3 rows read back as 6

A CSV exported on Windows, opened in a text editor: a blank line between every two data rows; read back with code: extra blank lines between rows. The data was not duplicated — Python's csv module writes each line's ending as `\r\n`, and Windows' text layer then translates the `\n` inside it into `\r\n`, so the ending becomes `\r\r\n` — on read-back the extra `\r` counts as a line, and 3 data rows become 6. More bytes went in than rows out, while the data itself did not change by a single character — which is also why this gets misjudged as "a bug in the csv parser".

Measured here (Windows 11, Python 3.12.14; WSL Ubuntu 22.04 with Python 3.10.12 as the control): the same code lands `\r\r\n` per line on Windows and `\r\n` on Linux; reading back gives 6 rows on one side, 3 on the other. This pit only explodes on Windows — the same code runs fine on Linux/macOS — so it is usually found only when the script moves to Windows, or when someone switches to a Windows machine and files a bug. It throws nothing, reports nothing; writing looks fine, what breaks is the file's bytes, and it surfaces only on read-back.

## Reproduce it first

The probe is [probe-csv.py](probe-csv.py), run once under Windows python and WSL python3; the pandas and `lineterminator` comparisons are [probe-csv-pandas.py](probe-csv-pandas.py) and [probe-csv-lt.py](probe-csv-lt.py). Write the same three rows (a `name,note` header plus two data rows), once opening the file with `newline=''` and once without:

```text
# Windows 3.12.14
case1 newline='' bytes: b'name,note\r\nalice,"x,y"\r\nbob,"q""z"\r\n'
case2 no-newline bytes: b'name,note\r\r\nalice,"x,y"\r\r\nbob,"q""z"\r\r\n'
case3 readback rows: [['name', 'note'], [], ['alice', 'x,y'], [], ['bob', 'q"z'], []]
case3 row count: 6
```

case1 is the correct form (`open(path, 'w', newline='')`): every line ends with `\r\n`, the bytes are clean. case2 omits `newline=''`: every line ends with `\r\r\n`, one extra `\r`. case3 reads case2's file back with csv.reader: 6 rows, with 3 empty lists `[]` in between — 3 rows written, 6 read out. How to run:

```text
python probe-csv.py              # Windows
python3 probe-csv.py             # WSL / Linux, as the control
```

## The symptom changes with the reader

The same broken file looks different depending on how you read it (all measured). This matters: it explains why some people file the bug and others cannot reproduce it.

| Reader | What it sees in the broken file (`\r\r\n`) | Note |
| --- | --- | --- |
| `csv.reader` | 6 rows, with 3 `[]` in between | the blank lines show; the row count doubles |
| `csv.DictReader` | 2 rows | blank lines swallowed; the count looks right |
| `pandas.read_csv` | 2 rows (shape `(2,2)`) | same as above; blank lines skipped |
| raw bytes / line split | every line ends `\r\r\n`; splitting on CRLF leaves a `\r` on each line | the bytes are broken at this layer |

DictReader and pandas skip the blank lines, so the data row count looks correct — people on these two paths may never notice the file is broken. But the bytes are still `\r\r\n`, which is not standard CSV (RFC 4180 prescribes CRLF as the line ending, not CRLFCRLF); switch to a colleague using csv.reader, or a stricter parser, and every blank line pops out. So DictReader not raising does not mean the file is good.

Whether this bug shows up depends on the reader: the low-level csv.reader lays the blank lines out; the higher-level DictReader and pandas swallow them. In a data pipeline where the two ends use different libraries, the same broken file can explode on one end and sit quietly on the other — during triage each side suspects the other, while the bytes have been broken all along.

## Where the extra `\r` comes from

Two layers, each doing its part, stacked:

- The csv module's line terminator is hard-coded to `\r\n` (the CSV convention; RFC 4180 also prescribes CRLF), so csv.writer follows every row with `\r\n`.
- Python's text-mode file object translates newlines on write by default: `\n` → `os.linesep`, which on Windows is `\r\n`. So the `\n` inside the `\r\n` that csv already wrote gets translated again into `\r\n`, turning `\r\n` into `\r\r\n`.

![The write side, two layers stacked: csv.writer ends each row with \r\n; the Windows text layer translates the \n inside it into \r\n again, so the bytes on disk are \r\r\n — one extra \r per row; csv.reader reads back 6 rows with 3 blank rows in between, while DictReader and pandas swallow the blanks and read 2 rows. In the Linux lane os.linesep is \n, the text layer does not translate, the bytes are identical to the newline='' case, and the read-back is 3 rows.](assets/fig1_byte_layers.png)

Read-back is the mirror image. The file holds `row1\r\r\nrow2\r\r\n`; csv.reader breaks lines on `\r\n` or `\r`, so `\r\r\n` splits into "one data row + one blank row". Probe case8 spreads the bytes out, which is the most direct view:

```text
case8 raw repr: b'name,note\r\r\nalice,"x,y"\r\r\nbob,"q""z"\r\r\n'
case8 split on CRLF count: 4 ["'name,note\\r'", "'alice,\"x,y\"\\r'", "'bob,\"q\"\"z\"\\r'", "''"]
```

Split on CRLF and every line still carries a trailing `\r`, with one extra empty string at the end — that is where csv.reader's `[]` come from.

On Linux, `os.linesep` is `\n`, text mode does not translate `\n`, and the `\r\n` csv wrote lands as-is — both forms produce identical bytes (measured on WSL: case1 and case2 are byte-for-byte the same), and both read back as 3 rows. **This pit only exists on Windows**; the root cause is the Windows text layer's newline translation, not the csv module changing behavior on Linux.

Why does the text layer translate by default: it is behavior Python kept from its early days of treating files as plain text lines — on write, translate `\n` to the current platform's line ending; on read, translate back — so the same code reads and writes text correctly on any platform. For ordinary text this is a convenience; for a format like csv that **manages its own line endings**, it becomes a stack: csv already wrote the standard `\r\n`, the text layer does not know and translates the `\n` inside it once more. `newline=''` tells the text layer: I govern this file's newlines; do not touch them.

## How to fix it and how to check

The fix is one argument: open the file with `newline=''`.

```python
import csv
with open("out.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["name", "note"])
    writer.writerow(["alice", "x,y"])
```

The Python docs say it plainly in the csv module section: "If csvfile is a file object, it should be opened with `newline=''`" — the reason is exactly the translation layer above: `newline=''` tells the text layer not to touch newlines, so csv's own `\r\n` lands unchanged. The docs make the same demand on the read side, letting csv.reader see the raw bytes and handle line endings itself. Embedded `\n` fields — the ones tested here — read correctly either way, but the documented form puts `newline=''` on both sides; there is no need to bet on which field contents stay safe.

Some people try to dodge it by changing `lineterminator` — measured: setting `lineterminator` to `\n` without `newline=''` happens to land `\r\n` on Windows (csv writes `\n`, the text layer translates it to `\r\n`); it looks correct, but it is a coincidence produced by the text layer's translation, and it breaks on another platform or another form of writing; `lineterminator='\n'` with `newline=''` lands bare `\n`, against the CSV convention. There is only one right path: let csv's default `\r\n` be the line ending, and open the file with `newline=''`.

Two self-checks. After writing, look at the bytes: `open(path, 'rb').read()` — if `\r\r\n` appears at a line ending, `newline=''` was missed. Or count rows: if csv.reader reads back more rows than were written and the extras are empty lists `[]`, it is the same disease. To sweep existing files in bulk, scan each CSV's bytes:

```python
import glob
for p in glob.glob("*.csv"):
    with open(p, "rb") as f:
        if b"\r\r\n" in f.read():
            print("bad:", p)
```

Already-broken files can be repaired: read them in with csv.reader, skip the blank rows, write them back out with `newline=''`, and the line endings are clean again.

```python
import csv
with open("bad.csv", "r", newline="", encoding="utf-8") as fin, \
     open("good.csv", "w", newline="", encoding="utf-8") as fout:
    w = csv.writer(fout)
    for row in csv.reader(fin):
        if row:                      # skip the blank rows in the broken file
            w.writerow(row)
```

With `newline=''` on the read side, csv.reader turns the blanks split out of `\r\r\n` into `[]`, and `if row` filters exactly those out; `newline=''` on the write side guarantees no more stacking. After the repair, run the byte self-check above once more to confirm no `\r\r\n` remains.

## The rule

Python's csv module carries its own `\r\n` line endings; the Windows text layer translates `\n` to `\r\n` by default; the two stacked make every line end with `\r\r\n` and read back with blank rows in between. **Both writing and reading must use `open(..., newline='')`**; on Linux there is no such translation, so nothing shows. The symptom's visibility changes with the reader: csv.reader exposes the blank rows, DictReader and pandas swallow them and the row count looks normal, but the bytes remain broken, non-standard CSV. This is not a bug in the csv module — it is the text layer's newline translation stacking on CSV's own line endings. The docs require `newline=''` at open time; do that and it is settled. One sentence: when writing CSV, always open with `newline=''` — the docs' hard requirement.

---

Environment and reproduction: Windows build 26300.10251; Python 3.12.14 (Windows) and 3.10.12 (WSL Ubuntu 22.04.5); pandas 3.1.0; the probe scripts sit next to this article and were run once on each platform. Sources: Python documentation, [csv — CSV File Reading and Writing](https://docs.python.org/3/library/csv.html) ("If csvfile is a file object, it should be opened with newline=''"), docs.python.org, accessed 2026-12-18.
