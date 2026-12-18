import csv, os, tempfile
p = os.path.join(tempfile.gettempdir(), "yan-csv-pd.csv")
rows = [["name", "note"], ["alice", "x,y"], ["bob", 'q"z']]
with open(p, "w", encoding="utf-8") as f:
    csv.writer(f).writerows(rows)
with open(p, "rb") as f:
    print("raw:", repr(f.read()))
try:
    import pandas as pd
    df = pd.read_csv(p)
    print("pandas", pd.__version__, "shape", df.shape)
    print(df.to_dict("records"))
except ImportError:
    print("pandas not available")
os.remove(p)