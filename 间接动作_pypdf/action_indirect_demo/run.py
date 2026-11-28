"""Replay py-pdf/pypdf #4373: indirect action dictionaries break add_action.

Two snapshots of the library are vendored:

  vendor/pypdf-parent   py-pdf/pypdf @ 6d4a358d  (parent of the fix)
  vendor/pypdf-merged   py-pdf/pypdf @ 757b0fba  (merge of PR #4373)

Every case runs in its own isolated interpreter (`-I -B`) with one snapshot
on sys.path, because both snapshots install the same top-level package name.

Usage:
  python -B run.py --test            # run all cases on both snapshots
  python -B run.py --json PATH       # additionally write the full result as JSON
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

SNAPSHOTS = ("pypdf-parent", "pypdf-merged")
CASES = ("indirect-o", "indirect-next", "null-tail", "raw-name-value")

# What each case must do on the merged snapshot. The parent snapshot is
# measured, not asserted: its failures are the point of the replay.
EXPECT = {
    "indirect-o": {"ok": True, "o_is_indirect": True,
                   "appended_js": "app.alert('Second action');"},
    "indirect-next": {"ok": True,
                      "chain_js": ["app.alert('First action');",
                                    "app.alert('Second action');",
                                    "app.alert('Third action');"]},
    "null-tail": {"ok": True, "tail_is_null": True},
    "raw-name-value": {"ok": False, "raised": "ParseError",
                       "message": ("The type in a page object's additional-actions key "
                                    "must be a DictionaryObject: received type NameObject.")},
}

FIRST = "app.alert('First action');"
SECOND = "app.alert('Second action');"
THIRD = "app.alert('Third action');"


# ---------- case bodies (run inside the snapshot's interpreter) ----------

def _build_and_read(build: str, run: str) -> None:
    exec(compile(build + "\n" + run, "<case>", "exec"))


def _case_indirect_o() -> dict:
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter
    from pypdf.actions import JavaScript, PageTrigger
    from pypdf.generic import DictionaryObject, IndirectObject, NameObject
    from pypdf.errors import ParseError

    writer = PdfWriter()
    page = writer.add_blank_page(100, 100)
    first = JavaScript(FIRST)
    page[NameObject("/AA")] = DictionaryObject({NameObject("/O"): writer._add_object(first)})
    buf = BytesIO()
    writer.write(buf)
    buf.seek(0)

    page = PdfReader(buf).pages[0]
    try:
        page.add_action(PageTrigger.OPEN, JavaScript(SECOND))
    except ParseError as e:
        return {"ok": False, "raised": "ParseError", "message": str(e)}

    head = page["/AA"].get("/O")
    return {
        "ok": True,
        "o_is_indirect": isinstance(head, IndirectObject),
        "appended_js": str(page["/AA"]["/O"]["/Next"]["/JS"]),
    }


def _case_indirect_next() -> dict:
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter
    from pypdf.actions import JavaScript, PageTrigger
    from pypdf.generic import DictionaryObject, NameObject
    from pypdf.errors import ParseError  # noqa: F401  (both error shapes are possible)

    writer = PdfWriter()
    page = writer.add_blank_page(100, 100)
    first = JavaScript(FIRST)
    second = JavaScript(SECOND)
    first[NameObject("/Next")] = writer._add_object(second)
    page[NameObject("/AA")] = DictionaryObject({NameObject("/O"): first})
    buf = BytesIO()
    writer.write(buf)
    buf.seek(0)

    page = PdfReader(buf).pages[0]
    try:
        page.add_action(PageTrigger.OPEN, JavaScript(THIRD))
    except (ParseError, TypeError) as e:
        return {"ok": False, "raised": type(e).__name__, "message": str(e)}

    out = PdfWriter()
    out.add_page(page)
    buf2 = BytesIO()
    out.write(buf2)
    buf2.seek(0)
    chain = PdfReader(buf2).pages[0]["/AA"]["/O"]
    return {
        "ok": True,
        "chain_js": [str(chain["/JS"]),
                     str(chain["/Next"]["/JS"]),
                     str(chain["/Next"]["/Next"]["/JS"])],
    }


def _case_null_tail() -> dict:
    """Indirect /Next chain whose terminal /Next is a direct null; no add_action."""
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, NullObject, is_null_or_none
    from pypdf.actions import JavaScript

    writer = PdfWriter()
    page = writer.add_blank_page(100, 100)
    first = JavaScript(FIRST)
    second = JavaScript(SECOND)
    second[NameObject("/Next")] = NullObject()
    first[NameObject("/Next")] = writer._add_object(second)
    page[NameObject("/AA")] = DictionaryObject({NameObject("/O"): first})
    buf = BytesIO()
    writer.write(buf)
    buf.seek(0)

    page = PdfReader(buf).pages[0]
    out = PdfWriter()
    try:
        out.add_page(page)
    except Exception as e:
        return {"ok": False, "raised": type(e).__name__, "message": str(e)}

    buf2 = BytesIO()
    out.write(buf2)
    buf2.seek(0)
    tail = PdfReader(buf2).pages[0]["/AA"]["/O"]["/Next"]["/Next"]
    return {"ok": True, "tail_is_null": is_null_or_none(tail)}


def _case_raw_name_value() -> dict:
    from pypdf.actions import JavaScript, PageTrigger
    from pypdf.generic import DictionaryObject, NameObject
    from pypdf._writer import PdfWriter
    from pypdf.errors import ParseError

    writer = PdfWriter()
    page = writer.add_blank_page(100, 100)
    page[NameObject("/AA")] = DictionaryObject({NameObject("/O"): NameObject("/xyzzy")})
    try:
        page.add_action(PageTrigger.OPEN, JavaScript(FIRST))
    except ParseError as e:
        return {"ok": False, "raised": "ParseError", "message": str(e)}
    return {"ok": True}


CASE_FN = {
    "indirect-o": _case_indirect_o,
    "indirect-next": _case_indirect_next,
    "null-tail": _case_null_tail,
    "raw-name-value": _case_raw_name_value,
}


# ---------- harness ----------

def child(case: str, snapshot: str) -> dict:
    vendor = HERE / "vendor" / snapshot
    sys.path.insert(0, str(vendor))
    import pypdf
    if not Path(pypdf.__file__).resolve().is_relative_to(vendor.resolve()):
        print(json.dumps({"ok": False, "raised": "harness",
                          "message": f"pypdf loaded from {pypdf.__file__}, not vendor"}))
        raise SystemExit(1)
    return CASE_FN[case]()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--case")
    ap.add_argument("--vendor")
    args = ap.parse_args()

    if args.case:  # child mode: one case, one snapshot (ASCII-only on stdout)
        print(json.dumps(child(args.case, args.vendor)))
        raise SystemExit(0)

    results = {}
    failures = []
    for case in CASES:
        results[case] = {}
        for snapshot in SNAPSHOTS:
            cmd = [sys.executable, "-I", "-B", str(HERE / "run.py"),
                   "--case", case, "--vendor", snapshot]
            proc = subprocess.run(cmd, capture_output=True, timeout=120)
            out = (proc.stdout or b"").decode("utf-8", "replace").strip()
            err = (proc.stderr or b"").decode("utf-8", "replace").strip()
            results[case][snapshot] = (json.loads(out) if proc.returncode == 0 and out
                                       else {"ok": False, "raised": "harness",
                                             "message": err[-400:] or f"exit {proc.returncode}"})

    print(f"{'case':<18} {'snapshot':<14} result")
    for case in CASES:
        for snapshot in SNAPSHOTS:
            r = results[case][snapshot]
            if r["ok"]:
                detail = {k: v for k, v in r.items() if k != "ok"}
                detail = json.dumps(detail, ensure_ascii=False) if detail else ""
                tag = "ok  " + detail
            else:
                tag = f"    {r['raised']}: {r['message']}"
            print(f"{case:<18} {snapshot:<14} {tag}")
            if snapshot == "pypdf-merged":
                expect = {k: v for k, v in EXPECT[case].items()}
                got = {k: r.get(k) for k in expect}
                if got != expect:
                    failures.append((case, f"merged: {got} != {expect}"))

    if args.json:
        Path(args.json).write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {args.json}")

    if args.test and failures:
        print(f"\n{len(failures)} MISMATCH(ES):")
        for case, why in failures:
            print(f"  {case}: {why}")
        raise SystemExit(1)
    print("\nPASS" if args.test else "\n(measured; add --test to assert the merged expectations)")
