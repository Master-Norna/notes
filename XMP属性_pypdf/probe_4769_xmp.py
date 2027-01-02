"""Attribute-encoded XMP properties in pypdf PR #4769.

Run with PYTHONPATH pointing at the pypdf worktree to test. Without arguments
it uses a synthetic XMP packet whose dc:title / dc:creator / dc:subject are
attributes on a second rdf:Description. With a PDF path it reads that file's
XMP packet instead (e.g. PDFBOX-4753-0.pdf, which has three rdf:Description
elements and puts dc:title / dc:creator on the third).
"""
from __future__ import annotations

import sys
import warnings

import pypdf
from pypdf import PdfReader
from pypdf.generic import ContentStream
from pypdf.xmp import XmpInformation

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"

TWO_DESCRIPTIONS = (
    '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
    ' xmlns:xmp="http://ns.adobe.com/xap/1.0/">'
    '<rdf:Description rdf:about="" xmp:CreatorTool="Old Tool"/>'
    '<rdf:Description rdf:about="" dc:title="Old Title"'
    ' dc:creator="Old Author" dc:subject="Old Subject"/>'
    "</rdf:RDF>"
    '<?xpacket end="r"?>'
).encode("utf-8")


def make(stream_data: bytes) -> XmpInformation:
    stream = ContentStream(None, None)
    stream.set_data(stream_data)
    return XmpInformation(stream)


def read(xmp: XmpInformation, label: str) -> None:
    out = {}
    for attr in ("dc_title", "dc_creator", "dc_subject"):
        try:
            out[attr] = getattr(xmp, attr)
        except Exception as exc:  # noqa: BLE001
            out[attr] = f"!{type(exc).__name__}: {exc}"
    print(label, out)


def set_and_reload(xmp: XmpInformation) -> None:
    xmp.dc_title = {"x-default": "NEW TITLE"}
    xmp.dc_creator = ["NEW CREATOR"]
    xmp.dc_subject = ["NEW SUBJECT"]
    data = xmp.stream._get_data_without_caching()
    read(xmp, "after set (in memory):")
    read(make(data), "after set (reloaded):")


def main() -> None:
    print("pypdf:", pypdf.__file__)
    if len(sys.argv) > 1:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reader = PdfReader(sys.argv[1])
            raw = reader.trailer["/Root"]["/Metadata"].get_object().get_data()
        xmp = make(raw)
        read(xmp, "before:")
        set_and_reload(xmp)
    else:
        xmp = make(TWO_DESCRIPTIONS)
        read(xmp, "before:")
        set_and_reload(xmp)


if __name__ == "__main__":
    main()
