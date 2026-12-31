import sys
from io import BytesIO
from pathlib import Path

tree = sys.argv[1]
sys.path.insert(0, tree)
import pypdf
from pypdf import PdfReader

print("pypdf:", pypdf.__file__)
source = Path(__file__).with_name("probe_4653_float.py").read_text(encoding="utf-8")
prefix = source.split("for shape in", 1)[0]
namespace = {}
exec(prefix, namespace)
build = namespace["build"]
for strict in (False, True):
    for shape in (b"19.0", b"19.5"):
        try:
            reader = PdfReader(BytesIO(build(shape)), strict=strict)
            contents = reader.pages[0].get_contents()
            print(strict, shape, "OK", type(contents).__name__, len(contents.operations))
        except Exception as exc:
            print(strict, shape, "FAIL", type(exc).__name__, str(exc)[:100])
