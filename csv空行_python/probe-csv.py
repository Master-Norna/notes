# Python csv module: newline='' vs plain open() on Windows.
# ASCII only. Run on Windows python and WSL python3 for contrast.
import csv
import os
import sys
import tempfile

path = os.path.join(tempfile.gettempdir(), "yan-csv-probe.csv")
rows = [["name", "note"], ["alice", "x,y"], ["bob", 'q"z']]

print("platform:", sys.platform, sys.version.split()[0])

# case 1: correct usage, newline=''
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerows(rows)
with open(path, "rb") as f:
    data1 = f.read()
print("case1 newline='' bytes:", data1)

# case 2: plain open(), no newline=''
with open(path, "w", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerows(rows)
with open(path, "rb") as f:
    data2 = f.read()
print("case2 no-newline bytes:", data2)

# case 3: read back case2 with csv.reader, newline=''
with open(path, "r", newline="", encoding="utf-8") as f:
    back = list(csv.reader(f))
print("case3 readback rows:", back)
print("case3 row count:", len(back))

# case 4: read back case2 WITHOUT newline='' (universal newlines)
with open(path, "r", encoding="utf-8") as f:
    back2 = list(csv.reader(f))
print("case4 readback-no-newline rows:", back2)
print("case4 row count:", len(back2))

# case 5: what a naive splitlines-based reader sees
with open(path, "r", encoding="utf-8") as f:
    lines = f.read().splitlines()
print("case5 splitlines count:", len(lines), lines)

# case 7: DictReader on the bad file (case2 layout)
with open(path, "w", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerows(rows)
with open(path, "r", newline="", encoding="utf-8") as f:
    dr = list(csv.DictReader(f))
print("case7 DictReader rows:", dr)
print("case7 DictReader count:", len(dr))

# case 8: plain text iteration on the bad file, show the stray \r
with open(path, "w", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerows(rows)
with open(path, "rb") as f:
    raw8 = f.read()
print("case8 raw repr:", repr(raw8))
with open(path, "r", encoding="utf-8", newline="") as f:
    lines8 = f.read().split("\r\n")
print("case8 split on CRLF count:", len(lines8), [repr(x) for x in lines8])

# case 6: a quoted field with an embedded newline, written then read back
multiline = [["name", "note"], ["alice", "line1\nline2"]]
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerows(multiline)
with open(path, "rb") as f:
    data6 = f.read()
print("case6 write bytes:", data6)
with open(path, "r", newline="", encoding="utf-8") as f:
    back6 = list(csv.reader(f))
print("case6 read newline='' rows:", back6, "count:", len(back6))
with open(path, "r", encoding="utf-8") as f:
    back6b = list(csv.reader(f))
print("case6 read no-newline rows:", back6b, "count:", len(back6b))

os.remove(path)