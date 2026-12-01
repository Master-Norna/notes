"""Five /Indexed images, four pypdf builds: what each build hands back.

The five cases are built once per run by `probe.py` with the vendored build
itself, so every row is what `page.images[0]` gives a reader of that build.
Three of them are read by every build; the fourth column is the state after
the later fix, which shows the two regressions are independent.

    python -B run.py          # print the table
    python -B run.py --test   # assert every cell, print ALL PASS

`vendor/pypdf-711` is the last release before the security fix, `pypdf-720`
ships it, `pypdf-cmykfix` has the first follow-up merged, `pypdf-merged` the
second. No pypdf needs to be installed and nothing is downloaded.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = sys.executable

BUILDS = {
    "711": HERE / "vendor" / "pypdf-711",
    "720": HERE / "vendor" / "pypdf-720",
    "cmykfix": HERE / "vendor" / "pypdf-cmykfix",
    "merged": HERE / "vendor" / "pypdf-merged",
}

COLUMNS = ["711", "720", "cmykfix", "merged"]

# For every build and case: the file name, the container, the byte count, or
# "error" when reading the image raises.
EXPECTED = {
    "711": {
        "unknown-base": ("Im0.png", "PNG", 68),
        "nested-indexed": ("Im0.png", "PNG", 68),
        "empty-lookup": "error",
        "cmyk-base": ("Im0.png", "PNG", 190),
        "rgb-base": ("Im0.png", "PNG", 71),
    },
    "720": {
        "unknown-base": "error",
        "nested-indexed": "error",
        "empty-lookup": "error",
        "cmyk-base": ("Im0.tif", "TIFF", 12428),
        "rgb-base": ("Im0.png", "PNG", 71),
    },
    "cmykfix": {
        "unknown-base": "error",
        "nested-indexed": "error",
        "empty-lookup": "error",
        "cmyk-base": ("Im0.png", "PNG", 190),
        "rgb-base": ("Im0.png", "PNG", 71),
    },
    "merged": {
        "unknown-base": ("Im0.png", "PNG", 68),
        "nested-indexed": ("Im0.png", "PNG", 68),
        "empty-lookup": ("Im0.png", "PNG", 68),
        "cmyk-base": ("Im0.png", "PNG", 190),
        "rgb-base": ("Im0.png", "PNG", 71),
    },
}


def run_probe(vendor: Path) -> dict:
    completed = subprocess.run(
        [PYTHON, "-I", "-B", str(HERE / "probe.py"), str(vendor)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(completed.stdout)


def cell(case: dict) -> str:
    if "error" in case:
        return case["error"].split(":")[0]
    return f"{case['format']} {case['bytes']} B"


def check(build: str, report: dict, errors: list[str]) -> None:
    for case in report["cases"]:
        want = EXPECTED[build][case["id"]]
        if want == "error":
            if "error" not in case:
                errors.append(f"{build}/{case['id']}: expected an error, got {cell(case)}")
            continue
        if "error" in case:
            errors.append(f"{build}/{case['id']}: expected {want[0]}, got {case['error']}")
            continue
        got = (case["name"], case["format"], case["bytes"])
        if got != want:
            errors.append(f"{build}/{case['id']}: expected {want}, got {got}")


def main() -> None:
    reports = {build: run_probe(vendor) for build, vendor in BUILDS.items()}
    cases = [case["id"] for case in reports["720"]["cases"]]

    width = max(len(case) for case in cases) + 2
    header = "case".ljust(width) + "".join(column.ljust(20) for column in COLUMNS)
    print(header)
    print("-" * len(header))
    for index, case_id in enumerate(cases):
        row = case_id.ljust(width)
        for column in COLUMNS:
            row += cell(reports[column]["cases"][index]).ljust(20)
        print(row.rstrip())

    if "--test" not in sys.argv:
        return
    errors: list[str] = []
    for build in COLUMNS:
        check(build, reports[build], errors)
    if errors:
        for error in errors:
            print("FAIL:", error)
        raise SystemExit(1)
    print("\nALL PASS")


if __name__ == "__main__":
    main()
