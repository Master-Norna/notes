"""Literal-string escapes in pypdf PR #4772 (base 16acf041 vs head b2786436).

Run with PYTHONPATH pointing at the pypdf worktree to test. With no argument
it parses synthetic literal strings through read_string_from_stream(). Give
a tika-935996.pdf path to also print its /Creator and /Title.
"""
from __future__ import annotations

import sys
from io import BytesIO

import pypdf
from pypdf import PdfReader
from pypdf.generic._utils import read_string_from_stream

CASES = [
    rb"(\400)",
    rb"(A\777B)",
    rb"(\4010)",
    rb"(\377)",
    rb"(\h)",
    rb"(\-)",
    rb"(\8)",
    rb"(\/)",
    rb"(a\nb)",
    rb"(a\\b)",
    rb"(a\(b\)c)",
]


def parse(raw: bytes) -> bytes:
    return bytes(read_string_from_stream(BytesIO(raw)).original_bytes)


def main() -> None:
    print("pypdf:", pypdf.__file__)
    for raw in CASES:
        print(f"{raw!r:16} -> {parse(raw)!r}")
    if len(sys.argv) > 1:
        metadata = PdfReader(sys.argv[1]).metadata
        print("Creator:", repr(metadata.get("/Creator")))
        print("Title:", repr(metadata.get("/Title")))


if __name__ == "__main__":
    main()
