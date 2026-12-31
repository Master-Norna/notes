"""Probe #4653: stream /Length that is not a number, several shapes."""

import sys
from io import BytesIO

tree = sys.argv[1]
sys.path.insert(0, tree)
import pypdf

print("pypdf from:", pypdf.__file__)
from pypdf import PdfReader
from pypdf.generic import ContentStream

SHAPES = {
    "dict": b"<< /NotANumber true >>",
    "name": b"/NotANumber",
    "bool": b"true",
    "string": b"(12)",
    "array": b"[1 2 3]",
    "null": b"null",
}


def build(length_value: bytes) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>",
        b"<< /Length " + length_value + b" >>\nstream\nBT /F1 12 Tf ET\nendstream",
    ]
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


for name, shape in SHAPES.items():
    try:
        reader = PdfReader(BytesIO(build(shape)))
        cs = reader.pages[0].get_contents()
        ops = cs.operations if isinstance(cs, ContentStream) else None
        print(f"{name:8s} OK  contents={type(cs).__name__} ops={len(ops) if ops is not None else None}")
    except Exception as exc:
        print(f"{name:8s} FAIL {type(exc).__name__}: {exc}")
