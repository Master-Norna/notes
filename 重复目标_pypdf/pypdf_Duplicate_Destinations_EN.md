# Why the second PDF's bookmarks still point to the first after a merge

When `PdfWriter.append()` merges two PDFs that both contain same-named destinations, links and bookmarks from the second document can still point to the first. The LaTeX scenario in [#4732](https://github.com/py-pdf/pypdf/issues/4732) repeats `section.1` and `page.1` in each document; appending the same GeoTopo document twice in the issue sent all 480 named links and 35 bookmarks from the second copy to the first. The current [#4733](https://github.com/py-pdf/pypdf/pull/4733) head `2ee5875` fixes ordinary `append` name-tree collisions, but `PdfWriter(clone_from=...)` that preserves the old catalog `/Dests` still leaves the second document's links pointing to page 0. As of 2027-01-02, the PR is still open.

## Two places for same-named destinations

In PDF, the legacy catalog `/Dests` is a direct dictionary, while `/Names/Dests` is a name tree. When pypdf reads named destinations, `_get_named_destinations_tree()` checks catalog `/Dests` first and looks at `/Names/Dests` only when it is absent (`_doc_common.py:559-574`). If a document retains both entry points, `reader.named_destinations` therefore prefers the legacy dictionary.

In the probe, the legacy keys are `NameObject` and the new-style keys are `TextStringObject`, but both appear as `'/section.1'` in `named_destinations`. A `destination` is `[page_ref, /Fit]`: the legacy form attaches it under the catalog's `/Dests` dictionary, whereas the new form attaches it under the `/Names` array of `/Names/Dests`. pypdf recognizes both forms for compatibility with older documents; when writing, checking only the latter object misses the former. Seeing the same name does not mean that both trees have been unified.

The write-side check looks only at the new name tree. In #4733, `_merge__process_named_dests()` uses `"/Names" in self._root_object` and `get_named_dest_root()` to determine collisions (`_writer.py:3201-3203`). `clone_from()` clones the root dictionary (`_writer.py:1381-1411`), so the old `/Dests` remains there; afterward, `get_named_dest_root()` creates `/Names/Dests` when the writer lacks `/Names` (`_doc_common.py:466-495`). The merged document can consequently contain both sets of keys, and reading and writing have ended up with different indexes.

The portable criterion is: unify same-named destinations into the same index before deciding whether to rename them or use explicit destinations.

![Reading prefers catalog /Dests while the write-side collision check looks only at /Names/Dests; ordinary append is rewritten to page 5, but the clone_from path that retains legacy /Dests still resolves to page 0](assets/fig1_two_indexes.png)

## Explicit destinations avoid name collisions

Name-tree keys must be unique, so another entry with the same name cannot simply be added. Instead of generating a new name, #4733 rewrites internal references in the subsequent document to explicit destination arrays. The issue also considers renaming and updating every reference; the current head implements the explicit-array approach.

An explicit array carries the page reference and `/Fit` directly, so reading does not go through a name lookup. Names in the first document still point to its pages, while links and bookmarks from the second document point to the correct pages after merging. Renaming would require synchronizing references in outlines, annotations and actions, which is a larger change.

Explicit arrays handle only internal references in the second document. If another document still accesses the merged file through `/section.1`, that name still belongs to the first document and should not be expected to point automatically to the second. That is the trade-off of the explicit-destination approach discussed in the issue.

## Minimal reproduction

The probe creates two three-page documents, both using the name `/section.1`: the first document's target is page 0 and the second document's target is page 2. After merging, the second link should resolve to page 5. The numbers below are the resolved page number of the second link; all five cases can be rerun with the same script without an external PDF.

| Case | base `94bc845c` | head `2ee5875` |
| --- | ---: | ---: |
| Two new name trees, ordinary append | 0 | 5 |
| Legacy `/Dests` in the first document, ordinary append | 0 | 5 |
| Legacy `/Dests` in the first document, append after `clone_from` | 0 | 0 |
| Legacy `/Dests` in the second document, ordinary append | 0 | 5 |
| Legacy `/Dests` in both documents, append after `clone_from` | 0 | 0 |

Checking only that the name tree has no duplicate key is insufficient: the structure can be valid while the link still points to the old page. A reproduction must read both the second link's raw `/Dest` and its final page number, and also check that the first document's target has not been overwritten.

On the head's ordinary-append path, the link is an explicit page array and the root dictionary contains only `/Names`. In the two `clone_from` cases, both `/Names` and `/Dests` are retained, and the second `/Dest` is still `'/section.1'`.

The probe prints both `raw` and `page`: ordinary append has a page array as `raw` and `page=5`; `legacy_clone` has `raw='/section.1'` and `page=0`. In both cases the reader can find the name, but it points to the first document. Both documents using legacy `/Dests` give the same result, showing that the decisive condition is the writer retaining the old dictionary, not the second document's new name tree alone.

The expected result for `legacy_clone` is always page 5. Base and head give the same result in these two cases, so this is an existing path not covered by the PR, not a regression introduced by #4733.

## Why the rewrite branch was not reached

The approach in #4733 is to avoid writing a duplicate name tree on a collision. It records `named_dest_collisions[title]` as an explicit destination and, when cloning outlines and annotations, replaces `/Dest` or `/A /D` with that array (`_writer.py:3227-3240`, `3459-3495`, `3654-3680`).

`legacy_clone` does not enter this branch because `is_collision` is false: the writer looks for a duplicate only in the new name tree, while the reader found it in the old `/Dests`. The link retains its name, and reading it back resolves through the old dictionary to page 0.

This path does not require a hand-written PDF containing both kinds of keys. The first legacy document uses only catalog `/Dests`; `clone_from()` preserves it, and merging makes pypdf create `/Names`. The reproduction is a state produced by the library itself.

## Tests and reproduction

The current head's `tests/test_writer.py -k named_destination` run gives **59 passed, 365 deselected**. The new tests cover ordinary collisions, indirect objects and page subsets, but not the combination of `clone_from` with an old `/Dests`.

The test and probe input states are different: ordinary merge cases do not automatically preserve the old root dictionary from `clone_from`. To cover this path, a test must first construct a document with legacy `/Dests`, then perform `clone_from` and `append`, and finally read the second link. That allows the test to discover both whether ordinary collisions are rewritten and whether the old dictionary is still read; checking only one of those can make an incorrect page look normal.

We also checked the upstream [resources/example.pdf](https://github.com/py-pdf/pypdf/blob/2ee5875ace91e2048d1b938620f4810e94206499/resources/example.pdf). The old document exposes `/h.k8kqc8625erp` to page 0, while the second document's same-named destination is page 2; after `clone_from` and merging into four pages, the second link still resolves to page 0. This sample points to the same fork as the synthetic matrix.

Two larger resources provide another check. `issue-604.pdf` has 137 pages; after appending it twice, base has 64 annotation page numbers in the second copy that disagree with the expected pages, while head has 0. All 77 outline items in the second copy are shifted by 137 pages on head. For `pdflatex-outline.pdf`, mismatched annotation page numbers in the second copy go from 1 to 0.

Among 57 resources, 54 that can be appended once normally have identical output hashes on both sides; three encrypted files both sides report `FileNotDecryptedError` for. Only four outputs change under a second append.

We also ran the same probe as an independent assertion and checked `pypdf.__file__` when the test started. On base, the assertion that ordinary append should reach page 5 fails (actual 0; `1 failed, 2 passed`), while head gives `3 passed`. This prevents pytest from importing head from the test directory and masking the red/green comparison.

Run the probe from the Note repository root. The base is a detached worktree at the current PR base `94bc845c`:

```powershell
$base = '<pypdf checkout at 94bc845c>'
$head = '<pypdf checkout at 2ee5875>'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B <article-folder>\probe_4733.py
$env:PYTHONPATH = $head
python -B <article-folder>\probe_4733.py
```

The first line should print `pypdf/__init__.py` under the corresponding worktree, avoiding an accidental import of another pypdf from site-packages. Between the two outputs, `names_append` changes from `page=0` to `page=5`, while `legacy_clone` is `page=0` on both.

Run the related tests in the head worktree:

```powershell
Set-Location $head
python -B -m pytest tests/test_writer.py -k named_destination -q -p no:cacheprovider -p no:pyvista
```

Upstream: `py-pdf/pypdf`, [#4733](https://github.com/py-pdf/pypdf/pull/4733), parent commit [`94bc845c`](https://github.com/py-pdf/pypdf/commit/94bc845ca04d1cf417a27fecad2a6352a4d71d2a), current head [`2ee5875`](https://github.com/py-pdf/pypdf/commit/2ee5875ace91e2048d1b938620f4810e94206499); the PR is open, with no merge commit.
