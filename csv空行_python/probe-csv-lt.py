import csv, os, tempfile
p = os.path.join(tempfile.gettempdir(), "yan-csv-lt.csv")
rows = [["name", "note"], ["alice", "x,y"], ["bob", 'q"z']]

# lineterminator='\n' but WITHOUT newline='' on open
with open(p, "w", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerows(rows)
with open(p, "rb") as f:
    print("lineterminator='\\n' + no newline='':", repr(f.read()))

# lineterminator='\n' WITH newline=''
with open(p, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerows(rows)
with open(p, "rb") as f:
    print("lineterminator='\\n' + newline='':   ", repr(f.read()))

os.remove(p)