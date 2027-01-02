# Form XObjects sharing one /Resources: pypdf's page.images lists 201 paths

A page's resources hold 200 Form XObjects sharing one indirect `/Resources` dictionary, and the dictionary contains a single image. Ask for `page.images.keys()`: base `16acf041` returns 201 entries, from `/Im0` and `['/Fm0', '/Im0']` all the way to prefixes 200 levels deep; [#4763](https://github.com/py-pdf/pypdf/pull/4763) head `bf1b677c` returns only `['/Im0']`. Replace the 200 flat forms with a chain of 1,200 nested forms and base breaks the recursion, with `PdfReadError` at the outermost level (`RecursionError` inside); head gives 1 key in 0.04 seconds. Issue #4762 was reported the same day by iammayankg, and the PR was opened by him with `Closes #4762`.

The keys returned by `page.images.keys()` are what `page.images[key]` uses to look an image back up: a top-level image is `'/Im0'`, an image inside a Form is a list of names `['/Fm0', '/Im0']`, and `_get_image()` walks the names segment by segment. Repeated prefix paths mean the same image object gets counted many times over in `for image in page.images`.

## A shared /Resources is not a tree

A Form XObject is a content stream PDF can `Do` repeatedly; it carries its own `/Resources` dictionary, whose `/XObject` can list images and other forms. One `/Resources` object being referenced by several forms is allowed by the PDF format and saves space.

`_get_ids_image()` looks for images along the resource dictionary and, on meeting a Form, passes `[*ancest, o]` to the next recursion level (base `pypdf/_page.py:781`). A top-level image is recorded as the string `/Im0` and a nested one as a list of names; each Form entered appends its name to `ancest`. In a normal Form chain each level is visited once, and each image gets one path. With sharing, one `/Resources` dictionary holds 200 names `/Fm0`…`/Fm199`, each of which points its `/Resources` back to the same dictionary, and base's list becomes `/Im0`, `['/Fm0', '/Im0']`, `['/Fm0', '/Fm1', '/Im0']`, … — 201 entries in all.

Base's `call_stack` short-circuits on `indirect_reference`, but the 200 forms that share `/Resources` each have their own reference, and with the name changing down the chain every level looks new to `call_stack`. Another sharing shape is each `/Resources` being its own dictionary whose `/XObject` entries point at one shared indirect dictionary; base scans that dictionary over and over too, while head's `seen_xobjects` recognizes it with a key of `("x", raw_x_object)` or `("r", raw_resources)`.

The issue measured the same synthetic page: at n=50, 100, 200, base `page.images.keys()` takes about 15, 112, 958 milliseconds and returns 51, 101, 201 keys. The probe here re-measured 0.01, 0.06, 0.47 seconds with 51, 101, 201 keys; head gives 1 key (`['/Im0']`) and 0.00 seconds at all three sizes. Growth looks cubic in n, which matches the linear search in `_i in call_stack` plus a full scan of the dictionary at each level.

![200 Form XObjects sharing one /Resources: base's keys() is 201 prefix paths (/Im0, ['/Fm0','/Im0'], ['/Fm0','/Fm1','/Im0'] ...), 0.47 seconds at n=200; head gives only ['/Im0'] in 0.00 seconds. On the 1,200-level deep chain base throws PdfReadError (RecursionError inside) and head returns 1 key in 0.04 seconds](assets/fig1_shared_resources.png)

## Deep chains, iteration and direct objects

`_get_ids_image()` and `_get_image()` each recursed once per nesting level. A 1,200-level Form chain runs 0.11 seconds on base and then throws `PdfReadError` with a `RecursionError` inside; head is iterative (`stack` is an explicit stack, children pushed in reverse to keep dictionary order), returning 1 key in 0.04 seconds, and the key is the path of 1,200 names.

`images[key]` fetches through `_get_image()`, and base recurses itself once per level; the same structure hits the recursion limit on lookup as well. Head turns it into a `while True` loop that drills down with `path` and `pos`, constructing an `ImageFile` only on `/Image`. The probe compared the error messages for a missing path, a path that is not an image and an empty path one by one; both trees give the same text.

Base also misses a Form XObject written directly in the page or Form dictionary: a direct object's `indirect_reference` is `None`, collides with the `None` the root level pushes into `call_stack`, and the recursion returns an empty list at once. Head's `seen_objects` uses `id()` for objects without a reference, and a test `test_images__direct_form_xobject` locks this cell: base gives `[]`, head gives `[["/Fm0", "/Im0"]]`.

One more edge: when the `/XObject` dictionary contains a value that is not a dictionary (a number, say), both sides log an `XObject resources are not a dictionary` warning and still list the sibling image `/Im0`; that test serves as a guard rail for the new implementation. Two cyclic forms (`/Fm0` points to `/Fm1`, `/Fm1` points back to `/Fm0`) also terminate — `seen_objects` stops it before the second lap, on head too.

## What head does

Head's `_get_ids_image()` does an iterative DFS preorder walk: `stack` holds `(dictionary, path, is_child_entry)`, `seen_objects` (`indirect_reference`, or `id()` when absent) skips visited objects; `seen_xobjects` deduplicates by the identity of the `/XObject` dictionary, with a key of `("x", raw_x_object)`, `("r", raw_resources)` or `("id", id(x_object))`. `is_child_entry` marks an entry taken from a dictionary at some level: only entries are checked against `/Subtype` for an image and recorded with a path; the root page dictionary does not take that branch. Reaching an Image node records one path. `_get_image()` is a `while` loop too, drilling down the path.

The two `seen` sets each do one job: `seen_objects` stops the same Form from being drilled into again, `seen_xobjects` stops the same `/XObject` dictionary from being scanned again by several parents. When the dictionary is an indirect object the key is its reference; when it is a direct `DictionaryObject` the key is `id()`, so both ways deduplicate. Children are `extend`ed into `stack` in reverse, so popping keeps dictionary order; the order of `images.keys()` therefore matches base's enumeration order. The portable criterion is: shared resources form a graph, not a tree to recurse over; deduplicate by object identity and give depth to an explicit stack.

`seen_xobjects` is global, so aliases of the same `/Resources` merge. When two forms share one `/Resources`, base lists `[["/Fm0", "/Im0"], ["/Fm1", "/Im0"]]` and head lists only the first; the image is still there, reachable along the `/Fm0` path. This is a deliberate deduplication on head's part, and #4762's `expected ids == ["/Im0"]` points the same way.

## Corpus and tests

Opening the 3,703 PDFBox corpus files under 5 MB one by one with `PdfReader` (out of 3,791 in the corpus), calling `page.images.keys()` on every page, base and head each wrote a JSONL; each file gets a 20-second timeout, and neither side has a timeout record or an error line. Both sides have 3,703 lines, and a line-by-line comparison finds 9 that differ, of which 2 differ only in the object address inside a `LimitReachedError` message; after normalizing addresses, 7 real differences remain. All 7 are base's extra prefix paths being collapsed: a page of `PDFBOX-4157-0.pdf` goes from 5 entries to 1, `['/Im4']`; `PDFBOX-4955-1` through `-4` have the same shape; `PDFBOX-4172-2` and `-3` go from a long list of prefix paths to 4 flat keys per page. The set of unique images by object number is unchanged.

For the 76 readable PDFs under the repository's `resources`, the key names and per-image sha256 records are identical on both sides (the `get_base_*.json` and `get_head_*.json` files hash the same). Page 2 of the real arXiv paper `2508.13113v2.pdf` from the issue has 2,296 `/Form` objects sharing one `/Resources` object: in the issue report `list(page.images)` did not finish in over 10 seconds; re-measured here, base takes 20 seconds and then `RecursionError`, while head returns 10 keys in 0.25 seconds.

| Synthetic case | base `16acf041` | head `bf1b677c` |
| --- | --- | --- |
| 200 forms sharing `/Resources` | 201 keys, 0.47 s | 1 key `['/Im0']`, 0.00 s |
| 1,200-level deep chain | `PdfReadError` (`RecursionError`), 0.11 s | 1 key, 0.04 s |
| Direct Form XObject | `[]` | `[["/Fm0", "/Im0"]]` |

The new tests add 7 cases to `tests/test_images.py`: 200 forms sharing `/Resources`, 100 forms sharing an `/XObject` dictionary, a 1,200-level deep chain, a direct (non-indirect) Form, a bad `/XObject` that keeps the sibling image, cyclic forms, and a call with explicit ancest/call_stack. Four of them, shared resources, shared `/XObject` dictionary, deep chain and cyclic forms, carry `@pytest.mark.timeout(5)`. The last one guards the old calling convention: calling `_get_ids_image(form_obj, ancest=["/Fm0"], call_stack=[])` directly still returns `[["/Fm0", "/Im0"]]` from the `ancest` passed in; the signature is unchanged, and the `call_stack` passed in is absorbed into `seen_objects`. On head all 7 pass; `tests/test_images.py` with network tests skipped is 64 passed and 13 failed, all environment failures for samples missing from `sample-files`. The whole PR is 2 files, +298/−89 (`pypdf/_page.py` takes 205 lines, `tests/test_images.py` 182).

## How to reproduce

The probe `probe_4763_shared.py` builds only synthetic PDFs with `PdfWriter` and needs no external sample: one 72×72 page, one 1×1 grayscale image, 200 forms whose `/Resources` all point at the same `IndirectObject`; the deep-chain part nests 1,200 forms one inside another. This machine is Windows, Python 3.12.14. From the Note repository root:

```powershell
$base = '<pypdf checkout at 16acf041>'
$head = '<pypdf checkout at bf1b677c>'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B <article-folder>\probe_4763_shared.py
$env:PYTHONPATH = $head
python -B <article-folder>\probe_4763_shared.py
```

Base prints `shared_resources: n=50/100/200 keys=51/101/201` (0.01/0.06/0.47 s) and `deep_chain: n=1200 PdfReadError after 0.11s`; head prints `keys=1 ['/Im0'] 0.00s` at all three sizes and `deep_chain: n=1200 keys=1 0.04s`.

Upstream: `py-pdf/pypdf`, [#4763](https://github.com/py-pdf/pypdf/pull/4763), [#4762](https://github.com/py-pdf/pypdf/issues/4762), parent commit [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48), current head [`bf1b677c`](https://github.com/py-pdf/pypdf/commit/bf1b677c54168401f36fdcb05bfd5afbdc585e12); the PR is open, with no merge commit.
