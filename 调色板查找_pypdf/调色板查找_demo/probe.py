"""Build five small PDFs and read their single image back with one pypdf build.

Each case is a complete PDF written by the vendored pypdf itself, so the
picture a case reports is what `page.images[0]` gives a reader of that build.
The vendored tree is put in front of `sys.path`; nothing else is imported.

    python -B probe.py <vendor-dir>

Prints one JSON object: {"build": ..., "cases": [{...}, ...]}.
"""

from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

VENDOR = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(VENDOR))

from pypdf import PdfReader, PdfWriter  # noqa: E402
from pypdf.generic import (  # noqa: E402
    ArrayObject,
    ByteStringObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)

import pypdf  # noqa: E402

assert Path(pypdf.__file__).resolve().is_relative_to(VENDOR), pypdf.__file__

OUT = Path(__file__).resolve().parent / "cases"
OUT.mkdir(exist_ok=True)

# A 4x1 RGB lookup for a legal /Indexed image.
RGB_LOOKUP = b"\x00\x00\x00\xff\x00\x00\x00\xff\x00\x00\x00\xff"
# White, cyan, mid-tone, black: four CMYK entries.
CMYK_LOOKUP = bytes([0, 0, 0, 0, 255, 0, 0, 0, 128, 64, 32, 16, 0, 0, 0, 255])


def nested_indexed() -> ArrayObject:
    return ArrayObject([
        NameObject("/Indexed"),
        NameObject("/DeviceRGB"),
        NumberObject(1),
        ByteStringObject(b"\x00\x00\x00\xff\xff\xff"),
    ])


CASES = [
    {
        "id": "unknown-base",
        "note": "/Indexed over a base name pypdf does not know, hival 999",
        "base": NameObject("/SomethingUnknown"),
        "hival": 999,
        "lookup": b"\x00\xff",
        "size": (2, 1),
        "data": b"\x00\x01",
    },
    {
        "id": "nested-indexed",
        "note": "/Indexed whose base is another /Indexed, hival 999",
        "base": nested_indexed(),
        "hival": 999,
        "lookup": b"\x00\xff",
        "size": (2, 1),
        "data": b"\x00\x01",
    },
    {
        "id": "empty-lookup",
        "note": "/Indexed with an empty lookup and a valid hival 1",
        "base": NameObject("/SomethingUnknown"),
        "hival": 1,
        "lookup": b"",
        "size": (2, 1),
        "data": b"\x00\x01",
    },
    {
        "id": "cmyk-base",
        "note": "/Indexed over /DeviceCMYK, 64x64, a legal 4-entry lookup",
        "base": NameObject("/DeviceCMYK"),
        "hival": 3,
        "lookup": CMYK_LOOKUP,
        "size": (64, 64),
        "data": bytes(range(4)) * 1024,
    },
    {
        "id": "rgb-base",
        "note": "/Indexed over /DeviceRGB, 4x1, a legal 4-entry lookup",
        "base": NameObject("/DeviceRGB"),
        "hival": 3,
        "lookup": RGB_LOOKUP,
        "size": (4, 1),
        "data": bytes([0, 1, 2, 3]),
    },
]


def build(case: dict) -> Path:
    writer = PdfWriter()
    page = writer.add_blank_page(*case["size"])
    stream = DecodedStreamObject()
    stream.set_data(zlib.compress(case["data"]))
    stream.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Image"),
        NameObject("/Width"): NumberObject(case["size"][0]),
        NameObject("/Height"): NumberObject(case["size"][1]),
        NameObject("/BitsPerComponent"): NumberObject(8),
        NameObject("/Filter"): NameObject("/FlateDecode"),
        NameObject("/ColorSpace"): ArrayObject([
            NameObject("/Indexed"),
            case["base"],
            NumberObject(case["hival"]),
            ByteStringObject(case["lookup"]),
        ]),
    })
    ref = writer._add_object(stream)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): ref}),
    })
    path = OUT / f"{case['id']}.pdf"
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def read(case: dict) -> dict:
    path = build(case)
    record = {"id": case["id"], "note": case["note"]}
    try:
        image = PdfReader(str(path)).pages[0].images[0]
        record.update({
            "name": image.name,
            "format": image.image.format,
            "mode": image.image.mode,
            "bytes": len(image.data),
            "size": list(image.image.size),
        })
    except Exception as error:  # noqa: BLE001
        record["error"] = f"{type(error).__name__}: {error}"
    return record


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = {
        "build": VENDOR.name,
        "cases": [read(case) for case in CASES],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
