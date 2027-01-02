"""Reproduce named-destination collisions for pypdf PR #4733.

Run with PYTHONPATH pointing at the pypdf worktree to test. Each document
has three pages. The first document's target is page 0; the second's is
page 2, so the correct merged page for the second link is page 5.
"""
from io import BytesIO

import pypdf
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

NAME = "/section.1"


def write_bytes(writer):
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def make_doc(target_page, legacy):
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(100, 100)
    destination = ArrayObject([
        writer.pages[target_page].indirect_reference,
        NameObject("/Fit"),
    ])
    if legacy:
        # Legacy catalog dictionary form.
        writer.root_object[NameObject("/Dests")] = DictionaryObject({
            NameObject(NAME): destination,
        })
    else:
        # Name-tree form.
        names = ArrayObject([TextStringObject(NAME), destination])
        writer.root_object[NameObject("/Names")] = DictionaryObject({
            NameObject("/Dests"): DictionaryObject({
                NameObject("/Names"): names,
            }),
        })
    link = DictionaryObject({
        NameObject("/Type"): NameObject("/Annot"),
        NameObject("/Subtype"): NameObject("/Link"),
        NameObject("/Rect"): writer.pages[0].mediabox,
        NameObject("/Dest"): TextStringObject(NAME),
    })
    writer.add_annotation(page_number=0, annotation=link)
    return write_bytes(writer)


def resolve(reader, value):
    if isinstance(value, str):
        dest = reader.named_destinations.get(value)
        if dest is None:
            return "missing"
        return reader.get_destination_page_number(dest)
    if isinstance(value, ArrayObject) and value:
        return reader._get_page_number_by_indirect(value[0])
    return "other"


def run_case(label, first_legacy, second_legacy, clone):
    first = make_doc(0, first_legacy)
    second = make_doc(2, second_legacy)
    if clone:
        writer = PdfWriter(clone_from=BytesIO(first))
    else:
        writer = PdfWriter()
        writer.append(BytesIO(first))
    writer.append(BytesIO(second))
    reader = PdfReader(BytesIO(write_bytes(writer)))
    raw = reader.pages[3]["/Annots"][0].get_object().get("/Dest")
    print(
        f"{label}: pages={len(reader.pages)} "
        f"root_Names={'/Names' in reader.root_object} "
        f"root_Dests={'/Dests' in reader.root_object} "
        f"raw={raw!r} page={resolve(reader, raw)} expected=5"
    )


if __name__ == "__main__":
    print("pypdf:", pypdf.__file__)
    run_case("names_append", False, False, False)
    run_case("legacy_append", True, False, False)
    run_case("legacy_clone", True, False, True)
    run_case("second_legacy_append", False, True, False)
    run_case("both_legacy_clone", True, True, True)
