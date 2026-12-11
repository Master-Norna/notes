# The mode the author said had not changed did change: pypdf merges font lookup for both modes

The body of [#4620](https://github.com/py-pdf/pypdf/pull/4620) contains one sentence: `plain text mode did not change`. I ran it as an assertion. On the same PDF, plain mode on main produces text (garbled, but no exception); on this PR it raises `AttributeError: 'NoneType' object has no attribute 'get_object'`.

## What changed

pypdf extracts text in two modes. Plain mode concatenates strings in content-stream order; layout mode computes spacing and line breaks from coordinates. Each has its own font lookup: layout mode's `_layout_mode_fonts()` starts from the page's `/Resources` and walks up through `/Parent` when it finds no `/Font`; plain mode's `_get_fonts()` runs a separate traversal. The same page can end up with different fonts in the two modes, and the spacing and line breaks follow.

The fork is historical: layout mode was added later, kept its own font lookup, and never got merged back.

#4620 sets out to remove the difference. It adds `_create_fonts()` (`pypdf/_page.py:142`), which pulls out "build a Font object from the `/Font` dictionary" so both modes can share it. Only the same fonts through the same dereference can make the two outputs match.

The old `_layout_mode_fonts()` is deleted outright, with no reference left anywhere in the tree, and three docstrings in `_fixed_width_page.py` were changed along with it. That step says more about the intent than the new function does: this is not a patch on layout mode, it is two lookups collapsed into one.

## The position of one line

In the new function this line sits outside the `try` (line 155):

```python
font_dictionary = font_resources[font_name]
```

`DictionaryObject.__getitem__` dereferences as a side effect. If the page is not attached to a reader (`page.pdf is None`) and `/Font` holds a dangling `IndirectObject`, the dereference lands on `None.get_object()`.

On main the same line sits inside the `try` (starting at `_page.py:2020`), `except (AttributeError, TypeError)` catches it, and plain mode degrades to an Unknown font and keeps producing text. The PR moves the dereference outside the try, so the exception escapes — **plain mode raises it too**.

What stays inside the `try` is `Font.from_font_resource(font_dictionary)`; if no Font can be built it hits `continue` and the entry is skipped. When plain mode cannot read a font it falls back to Unknown, the text still comes out, the encoding is wrong, which is why the row below reads as garbage.

I built a page with `create_blank_page()`, wrote `/Font /F1` as `IndirectObject(99, 0, None)`, and ran each mode:

| Mode | main | #4620 |
| --- | --- | --- |
| plain | Text out (garbled, no exception) | `AttributeError` |
| layout | Empty string | `AttributeError` |

## Reachable when constructed, zero hits in real files

The sample is constructed: pages that come out of a normal `PdfReader` are attached to a reader. But `create_blank_page()` is public API, and calling `extract_text()` after building the page and before attaching it lands you in exactly this shape.

Real files give a different number. The first pass covered 174 files and 380 pages: 73 from `resources/`, the iss2877 set from `pdf_cache`, and 100 sampled JIRA attachments. iss2877 is listed separately because the PR claims the change affects only its 4 pages — it is a file with a malformed `/FontDescriptor`, which makes it the right control for checking whether the difference on both sides comes from the same place. The second pass grew to 311 files, first 50 pages each, 1,289 pages in total. Both modes, main against the PR: zero pages differ.

The sweep is straightforward: for each file, run `extract_text()` and `extract_text(extraction_mode="layout")` in both trees, dump the results to JSON, then compare file by file. Exceptions are recorded too — in this pass every exception matched on both sides, so any difference could only come from the text.

The PR itself claims 465 files with only the 4 pages of iss2877 changing, and that falls inside both of my passes.

So this is not "users are already hitting it"; it is "the summary in the PR body does not hold for one public usage".

Those two sentences have to be kept apart. **Reachable when constructed plus zero hits in real files argues for "worth raising, not blocking"**; calling it a defect overstates it, and calling it harmless lets the wrong sentence through.

## Another change that is not in the PR body

When `/Resources` is null or an empty dictionary, layout mode no longer looks for fonts on the parent page. `_get_page_resources()` returns an empty dictionary early on `is_null_or_none`, which cuts inheritance off; layout mode on main walks `/Parent` itself and picks up the parent's fonts.

| Page `/Resources` | main layout | #4620 layout | plain (both trees) |
| --- | --- | --- | --- |
| `null`, parent has `/F1` | `iiii ... end` | `""` | `""` |
| `{}`, parent has `/F1` | `iiii ... end` | `""` | `""` |

Under 32000-2 clause 7.7.3.4, "the first `/Resources` found while walking up `/Parent` is used in its entirety", so the `{}` cell is correct in the PR: the page declares its own resource dictionary, it is empty, and nothing is inherited. The `null` cell should keep inheriting under 7.3.9, where null is equivalent to absent, but plain mode does not inherit in either tree — that is existing behaviour and not something to pin on this PR.

"In its entirety" is the load-bearing part. Resource dictionaries are inherited along the page tree, the first one found takes effect as a whole, and the parent's `/Font` is not merged in key by key.

The PR body mentions only the changed warning text for null and says nothing about inheritance. Not blocking, but worth one sentence.

One improvement turned up along the way, also untested: when the page is not attached to a reader but the font is a direct dictionary, layout mode on main returns an empty string while the PR returns `hello`, matching plain mode. Right direction, no coverage.

I ran the PR's tests as well: `pytest tests/test_text_extraction.py -m "not samples and not enable_socket"` gives 130 passed, 33 deselected, and the new socket test on its own gives 2 passed. Those tests cover the positive case, both modes agreeing, and say nothing about pages that are not attached to a reader.

## Treat a negative sentence as an assertion

A sentence like "plain text mode did not change" is common in PR descriptions, reads like background, and is in fact a runnable assertion. When a change merges two paths into one, the other side is the first thing to check — the new code was written for both to share.

This PR's body offers three kinds of sentence: "plain text mode did not change", "both modes now read the same fonts", "the null warning changed". The second maps straight onto the new code and one run confirms it; the third is text in a warning, one look is enough; only the first looks like background and is actually a cross-mode assertion.

I turned it into a single row: the sentence, the code path it names, the smallest sample that runs, the result. Once the four cells are filled, a negative sentence is either a fact or a review comment. Left unfilled, it is just the author's summary.

The method is not clever: one sample, two modes, two trees, a few cells. The expensive part is remembering to run it.

Zero differences on real files proves this merge did not break the files I have; it does not prove that no public entry point changed. The two claims have different scopes: the first comes from a corpus sweep, the second only from a constructed sample.

The merge is right, and real files show no difference. What is wrong is that one sentence.
