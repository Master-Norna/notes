"""Check that no two labels overlap, every label stays inside, and labels sit in their boxes."""
from __future__ import annotations

import runpy
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
runpy.run_path(str(HERE / "make_fig.py"))

fig = plt.gcf()
fig.canvas.draw()
renderer = fig.canvas.get_renderer()
ax = fig.axes[0]

texts = [t for t in ax.texts if t.get_text().strip()]
extents = [(t.get_text()[:36], t.get_window_extent(renderer=renderer)) for t in texts]
problems = 0

for i, (label_i, box_i) in enumerate(extents):
    for label_j, box_j in extents[i + 1:]:
        if (min(box_i.x1, box_j.x1) - max(box_i.x0, box_j.x0) > 0
                and min(box_i.y1, box_j.y1) - max(box_i.y0, box_j.y0) > 0):
            problems += 1
            print(f"OVERLAP: {label_i!r} <-> {label_j!r}")

canvas = fig.bbox
for label, box in extents:
    if box.x0 < canvas.x0 - 0.5 or box.x1 > canvas.x1 + 0.5 or box.y0 < canvas.y0 - 0.5 or box.y1 > canvas.y1 + 0.5:
        problems += 1
        print(f"OUTSIDE: {label!r}")

# A label whose centre lies inside a rounded box must stay clear of the box edge.
boxes = [p.get_window_extent(renderer=renderer) for p in ax.patches]
for label, box in extents:
    cx, cy = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
    for outer in boxes:
        if outer.x0 <= cx <= outer.x1 and outer.y0 <= cy <= outer.y1:
            margin = 2.0
            if (box.x0 < outer.x0 + margin or box.x1 > outer.x1 - margin
                    or box.y0 < outer.y0 + margin or box.y1 > outer.y1 - margin):
                problems += 1
                print(f"SPILLS: {label!r} by "
                      f"{max(0, outer.x0 - box.x0, box.x1 - outer.x1):.1f}px horizontally")
            break

print(f"{len(texts)} labels, {len(boxes)} boxes, {problems} problems")
