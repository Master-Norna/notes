import sys
from io import BytesIO
tree = sys.argv[1]
sys.path.insert(0, tree)
import pypdf
from pypdf import PdfReader
print("pypdf:", pypdf.__file__)

def build(length_value):
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>",
        b"<< /Length " + length_value + b" >>\nstream\nBT /F1 12 Tf ET\nendstream",
    ]
    out = bytearray(b"%PDF-1.7\n"); offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out)); out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xp = len(out); out += b"xref\n0 %d\n" % (len(objects)+1) + b"0000000000 65535 f \n"
    for o in offsets: out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects)+1, xp)
    return bytes(out)

for shape in (b"19.0", b"19.5", b"-3", b"0"):
    try:
        r = PdfReader(BytesIO(build(shape)))
        cs = r.pages[0].get_contents()
        print(shape, "OK", type(cs).__name__, len(cs.operations) if cs is not None else None)
    except Exception as exc:
        print(shape, "FAIL", type(exc).__name__, str(exc)[:100])
