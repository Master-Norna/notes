"""Shared /Resources and deep Form XObject chains in pypdf PR #4763.

Run with PYTHONPATH pointing at the pypdf worktree to test (base 16acf041,
head bf1b677c). It builds a page whose n Form XObjects all share one indirect
/Resources dictionary holding a single image, then builds a 1,200-deep chain
of Form XObjects, and prints what page.images.keys() returns and how long it
takes.
"""
from __future__ import annotations

import time
from io import BytesIO

import pypdf
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject


def add_image(writer: PdfWriter) -> object:
    image = DecodedStreamObject()
    image.set_data(b"\x42")
    image.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Image"),
        NameObject("/Width"): NumberObject(1),
        NameObject("/Height"): NumberObject(1),
        NameObject("/ColorSpace"): NameObject("/DeviceGray"),
        NameObject("/BitsPerComponent"): NumberObject(8),
    })
    return writer._add_object(image)


def build_shared(n_forms: int) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=72, height=72)
    x_objects = DictionaryObject({NameObject("/Im0"): add_image(writer)})
    resources_ref = writer._add_object(DictionaryObject({NameObject("/XObject"): x_objects}))
    for i in range(n_forms):
        form = DecodedStreamObject()
        form.set_data(b"")
        form.update({
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/Resources"): resources_ref,
        })
        x_objects[NameObject(f"/Fm{i}")] = writer._add_object(form)
    page[NameObject("/Resources")] = resources_ref
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def build_chain(depth: int) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=72, height=72)
    child = add_image(writer)
    child_name = NameObject("/Im0")
    for i in range(depth):
        form = DecodedStreamObject()
        form.set_data(b"")
        form.update({
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/Resources"): DictionaryObject({
                NameObject("/XObject"): DictionaryObject({child_name: child})
            }),
        })
        child = writer._add_object(form)
        child_name = NameObject(f"/Fm{i}")
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/XObject"): DictionaryObject({child_name: child})
    })
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def measure(label: str, build, arg: int) -> None:
    page = PdfReader(BytesIO(build(arg))).pages[0]
    started = time.perf_counter()
    try:
        keys = page.images.keys()
        elapsed = time.perf_counter() - started
        preview = keys if len(str(keys)) < 160 else f"[{len(keys)} keys]"
        print(f"{label}: n={arg} keys={len(keys)} {preview!s} {elapsed:.2f}s")
    except Exception as exc:  # noqa: BLE001
        print(
            f"{label}: n={arg} {type(exc).__name__} after "
            f"{time.perf_counter() - started:.2f}s"
        )


if __name__ == "__main__":
    print("pypdf:", pypdf.__file__)
    for count in (50, 100, 200):
        measure("shared_resources", build_shared, count)
    measure("deep_chain", build_chain, 1200)
