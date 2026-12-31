import sys
from io import BytesIO
tree = sys.argv[1]
sys.path.insert(0, tree)
import pypdf
from pypdf import PdfReader

print("pypdf:", pypdf.__file__)

def build(length_value, with_length=True):
    head = b"<< /Length " + length_value + b" >>" if with_length else b"<< >>"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>",
        head + b"\nstream\nBT /F1 12 Tf ET\nendstream",
    ]
    out = bytearray(b"%PDF-1.7\n"); offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out)); out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    xp = len(out); out += b"xref\n0 %d\n" % (len(objects)+1) + b"0000000000 65535 f \n"
    for o in offsets: out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects)+1, xp)
    return bytes(out)

for strict in (False, True):
    for label, kw in (
        ("dict", dict(length_value=b"<< /X 1 >>")),
        ("null", dict(length_value=b"null")),
        ("missing", dict(length_value=b"", with_length=False)),
    ):
        try:
            r = PdfReader(BytesIO(build(**kw)), strict=strict)
            cs = r.pages[0].get_contents()
            print(f"strict={strict} {label:8s} OK {type(cs).__name__}")
        except Exception as exc:
            print(f"strict={strict} {label:8s} FAIL {type(exc).__name__}: {str(exc)[:80]}")
