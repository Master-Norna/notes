#!/usr/bin/env python3
"""Build three zips whose only difference is the filename byte encoding and the
UTF-8 flag (bit 11). Pure stdlib, no third-party packages. ASCII-only source:
the Chinese filename is written with \\u escapes so the file itself is safe to
open under any encoding.

Usage:  python probe-zip-build.py [outdir]
        (default outdir = %TEMP%\\yan-zip-probe)
"""
import os
import struct
import sys
import tempfile
import zlib

NAME = "\u4e2d\u6587\u6587\u4ef6.txt"   # the Chinese test name, via \u escapes
DATA = b"content\n"


def make_zip(path, name, data, encoder, utf8_flag):
    """Write a single-entry (stored) zip. Filename bytes = name.encode(encoder);
    general-purpose flag bit 11 set iff utf8_flag."""
    nb = name.encode(encoder)
    flag = 0x800 if utf8_flag else 0
    crc = zlib.crc32(data) & 0xFFFFFFFF
    lfh = struct.pack("<IHHHHHIIIHH",
                      0x04034b50, 20, flag, 0, 0, 0,
                      crc, len(data), len(data), len(nb), 0)
    cdh = struct.pack("<IHHHHHHIIIHHHHHII",
                      0x02014b50, 20, 20, flag, 0, 0, 0,
                      crc, len(data), len(data), len(nb),
                      0, 0, 0, 0, 0, 0)
    eocd = struct.pack("<IHHHHIIH",
                       0x06054b50, 0, 0, 1, 1,
                       len(cdh + nb), len(lfh + nb + data), 0)
    with open(path, "wb") as f:
        f.write(lfh + nb + data + cdh + nb + eocd)


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("TEMP", tempfile.gettempdir()), "yan-zip-probe")
    os.makedirs(outdir, exist_ok=True)
    specs = [
        ("gbk-noflag.zip", "gbk", False),
        ("utf8-flag.zip", "utf-8", True),
        ("utf8-noflag.zip", "utf-8", False),
    ]
    for fname, enc, flag in specs:
        p = os.path.join(outdir, fname)
        make_zip(p, NAME, DATA, enc, flag)
        with open(p, "rb") as f:
            head = f.read(64)
        namelen = struct.unpack("<H", head[26:28])[0]
        got_flag = struct.unpack("<H", head[6:8])[0]
        raw = head[30:30 + namelen]
        print("%-16s flag=0x%04x  rawname=%s" % (fname, got_flag, raw.hex()))
        print("%-16s   as gbk =%r" % ("", raw.decode("gbk", "replace")))
        print("%-16s   as utf8=%r" % ("", raw.decode("utf-8", "replace")))
    print("outdir =", outdir)


if __name__ == "__main__":
    main()