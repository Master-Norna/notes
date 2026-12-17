#!/usr/bin/env python3
"""Show what Python's zipfile makes of the three probe zips: the flag bit, the
decoded filename with codepoints, and the repair direction for each mangled case.
This is the "Python zipfile" column of the article's matrix plus the repair demo.

Usage:  python probe-zip-python.py [zipdir]
        (default zipdir = %TEMP%\\yan-zip-probe, i.e. what probe-zip-build.py makes)
"""
import os
import sys
import zipfile

ORIGINAL = "\u4e2d\u6587\u6587\u4ef6.txt"   # the Chinese test name, via \u escapes


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("TEMP", "."), "yan-zip-probe")
    for name in ("gbk-noflag.zip", "utf8-flag.zip", "utf8-noflag.zip"):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            print("missing", p)
            continue
        zf = zipfile.ZipFile(p)
        zi = zf.infolist()[0]
        fn = zi.filename
        cps = " ".join("U+%04X" % ord(c) for c in fn)
        print("%-16s flag=0x%04x  decoded=%r" % (name, zi.flag_bits, fn))
        print("%-16s   codepoints: %s" % ("", cps))
        for enc in ("gbk", "utf-8"):
            try:
                fixed = fn.encode("cp437").decode(enc)
                print("%-16s   cp437->%-5s = %r  (== original: %s)"
                      % ("", enc, fixed, fixed == ORIGINAL))
            except Exception as e:
                print("%-16s   cp437->%-5s FAILED: %s: %s"
                      % ("", enc, type(e).__name__, e))
        print()


if __name__ == "__main__":
    main()