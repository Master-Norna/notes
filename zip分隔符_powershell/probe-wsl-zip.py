# Linux-side view of a zip made on Windows: list entries, extract, show
# what lands on disk. Usage: python3 probe-wsl-zip.py <zip> <dest>
# ASCII only.
import os
import sys
import zipfile

zpath, dest = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(zpath)
names = z.namelist()
print("namelist:", names)
print("entries with backslash:", sum(1 for n in names if "\\" in n))
os.makedirs(dest, exist_ok=True)
z.extractall(dest)
for root, dirs, files in os.walk(dest):
    for f in files:
        rel = os.path.join(root, f)[len(dest):]
        print("ON-DISK:", rel)