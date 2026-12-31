"""Probe #4653: 17 shapes of a stream /Length, base vs head.

Adapted from the 2026-12-16 review probe (r4-quality/gt-4651-4653/probe_4653.py)
to take the tree as argv[1], like the other probes in this folder.
"""

import logging
import sys
from io import BytesIO

tree = sys.argv[1]
sys.path.insert(0, tree)
import pypdf
from pypdf import PdfReader

print("pypdf from", pypdf.__file__)


def make_pdf(length_expr, extra_objects=None):
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>",
        b"<< /Length " + length_expr + b" >>\nstream\nBT /F1 12 Tf ET\nendstream",
    ]
    if extra_objects:
        objects.extend(extra_objects)
    out = bytearray(b"%PDF-1.7\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref_position = len(out)
    out += b"xref\n0 %d\n" % (len(objects) + 1)
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_position,
    )
    return bytes(out)


cases = [
    ("int 19", b"19", None),
    ("negative int -1", b"-1", None),
    ("float 19.0", b"19.0", None),
    ("float 15.0 (wrong but float)", b"15.0", None),
    ("float 19.5", b"19.5", None),
    ("name /Foo", b"/Foo", None),
    ("string (19)", b"(19)", None),
    ("bool true", b"true", None),
    ("bool false", b"false", None),
    ("dict", b"<< /A 1 >>", None),
    ("array", b"[19]", None),
    ("null", b"null", None),
    ("indirect->19", b"5 0 R", [b"19"]),
    ("indirect->19.0", b"5 0 R", [b"19.0"]),
    ("indirect->dict", b"5 0 R", [b"<< /A 1 >>"]),
    ("indirect->null", b"5 0 R", [b"null"]),
    ("indirect dangling", b"5 0 R", None),
]

records = []


class H(logging.Handler):
    def emit(self, r):
        records.append(r.getMessage())


logging.getLogger("pypdf").addHandler(H())
logging.getLogger("pypdf").setLevel(logging.WARNING)

for name, expr, extra in cases:
    records.clear()
    pdf = make_pdf(expr, extra)
    try:
        reader = PdfReader(BytesIO(pdf))
        contents = reader.pages[0].get_contents()
        data = contents.get_data()
        result = "ok data=%r" % data[:45]
    except Exception as e:
        result = "%s: %s" % (type(e).__name__, str(e)[:90])
    warns = [m for m in records if "Length" in m]
    print("%-30s %s | warns=%r" % (name, result, warns))
