# One dereference too many: a pypdf form check crashes on a dangling reference

On page 6 of `PDFBOX-1037-0.pdf`, `extract_text(extraction_mode="layout")` on main returns an empty string; on the head of [#4662](https://github.com/py-pdf/pypdf/pull/4662) (`fc672153`), the same page throws `AttributeError: 'NoneType' object has no attribute 'get_object'`. The same file back in default plain mode is an empty string again — the exception is caught by an `except Exception` and leaves only a warning.

The PR adds form XObject text extraction to layout mode. Its previous revision wrote the traversal twice; Stefan's review on 12-17 asked for a shared implementation and the existing tests parametrized; in the rewritten `fc672153`, the new `select_form_xobject()` splits "is the operand of this `Do` a usable form" into six checks: the operand is not a name, there is no `/XObject` in the resources, `/XObject` is not a dictionary, the dictionary has no such entry, the entry is not a stream, the stream is an image. Any check that fails returns `None`, and the caller treats it as having no form. Two of the six checks have an extra `.get_object()` in front.

## Two `.get_object()` calls inside the six checks

head's `pypdf/_text_extraction/_form_xobject.py:85-104` (excerpt):

```python
    if not isinstance(operand, (str, bytes)):
        reason = "the operand is not a name"
    elif "/XObject" not in resources:
        reason = "no /XObject in the resources"
    else:
        xobjects = resources["/XObject"].get_object()
        if not isinstance(xobjects, DictionaryObject):
            reason = "/XObject is not a dictionary"
        elif operand not in xobjects:
            reason = "no such entry in /XObject"
        else:
            candidate = xobjects[operand].get_object()
            if not isinstance(candidate, StreamObject):
                reason = "the XObject is not a stream"
```

One at line 92, one at line 98. `DictionaryObject`'s subscript already dereferences (`generic/_data_structures.py:626`):

```python
    def __getitem__(self, key: Any) -> PdfObject:
        return cast(PdfObject, dict.__getitem__(self, key).get_object())
```

`[]` returns a value already dereferenced; what if `.get_object()` is called on it again? The default `PdfObject.get_object()` is `return self` (`generic/_base.py:199`) — on a normal object that call does nothing. Only `IndirectObject` really asks the reader (`IndirectObject.get_object()` calls `self.pdf.get_object(self)`, `_base.py:380`); when the target object does not exist in the file, the reader logs `Object 21 0 not defined.` and returns `None` (`_reader.py:744`, non-strict). At `None`, there is no method left to call: `.get_object()` on it raises.

## What this page contains

`PDFBOX-1037-0.pdf` is a real file in the PDFBox corpus, 6,594 bytes. Page 6 (zero-based index 5) has a content stream of just `q … /Z_Im0 Do Q`; the page's `/Resources` says `/XObject << /Z_Im0 21 0 R >>`, and object 21 is not defined in the file.

| tree | layout | plain |
| --- | --- | --- |
| base `a15ef0df` | `''` | `''` (warning `'NoneType' object is not subscriptable`) |
| head `fc672153` | `AttributeError` (`_form_xobject.py:98`) | `''` (warning `'NoneType' object has no attribute 'get_object'`) |
| two `.get_object()` calls removed | `''` | `''` (warning `the XObject is not a stream`) |

![The same dangling /Z_Im0: base skips Do and gets an empty string; head's [] has already been resolved by __getitem__ to None, and a second .get_object() raises AttributeError; with the two .get_object() calls removed, None goes to isinstance and falls into the reason branch](assets/fig1_two_derefs.png)

base's layout returns an empty string because it does not go through forms at all — that page has no text other than the `Do`. head's plain still returns an empty string because `_page.py:2140`'s `except Exception` swallows the same `AttributeError` into an `Impossible to decode XFormObject /Z_Im0: …` warning; layout has no such net, and the exception reaches `extract_text()`.

Both modes call the same function, but only plain turns `warn` on: layout's call (`_fixed_width_page.py:153`) does not pass it, and the function's docstring says layout has always ignored `Do` operands it cannot parse. Once the dangling entry is fixed, layout just quietly returns an empty string; plain gains one warning with a reason — `the XObject is not a stream`.

Each of the two `.get_object()` calls can blow up on its own: when `/XObject` itself dangles (`/Resources << /XObject 9 0 R >>`), line 92 throws first; when the entry dangles, line 98 does. Try a one-page synthetic PDF: the content is just `q /Z_Im0 Do Q`, object 9 undefined; head's layout throws `AttributeError` at each of the two places, base returns `''` at both.

## One crash in 1,200 files

Scan the first 1,200 files of the PDFBox corpus by size, smallest first (all under 8 MB): this is the only new error. layout output matches base in 1,158 files, changes in 42 (all adding text from forms, none losing a base token), and crashes in 1 — `PDFBOX-1037-0.pdf` page 6. The other error (`PDFBOX-4623-0.pdf`) throws `LimitReachedError` on both trees, differing only in the object address in the message, and is not counted as a difference.

One case in 1,200, but it is a regression of the kind that returns an empty string on base and throws for the whole page on head, and it lands on the PR's own tolerance path. `select_form_xobject`'s docstring says:

> Every other operand that names no usable XObject means the file references something it does not define, which `warn` reports.

What `warn` is there to report is exactly "a reference to something undefined". On this page it never gets the chance; it throws at the door first.

## Deleting the two `.get_object()` calls

`isinstance(None, DictionaryObject)` is False, and so is `isinstance(None, StreamObject)`. Delete the two `.get_object()` calls and the two type checks already there catch `None`, with the reason falling into the existing `reason` branch:

```python
        xobjects = resources["/XObject"]
        ...
            candidate = xobjects[operand]
```

The third row of the table above is what that change gives: layout returns `''` for both synthetic cases and the real sample, and plain's warning changes from the exception string to the normal reason. A regression test can add a dangling entry to the parameter table of `test_extract_text__form_xobject__ignores_non_form_operands`, plus one where `/XObject` itself dangles.

## How to reproduce

Run the same script on each tree with `PYTHONPATH` pointing at the tree root, and check the `PYPDF_FILE` the script prints — a default `python` here imports the released pypdf from site-packages, and without pointing it both trees run the same code. The script does two things: builds a minimal one-page PDF (content stream `q /Z_Im0 Do Q`, `/XObject << /Z_Im0 9 0 R >>`, object 9 not written), then calls `extract_text()` and `extract_text(extraction_mode="layout")` once each on the page, printing the output or the exception together with the top file name and line number. For the real sample, swap in page index 5 of `PDFBOX-1037-0.pdf`. The corpus section uses the same comparison: run layout on 1,200 files on both trees and compare output hashes.

## The other side of the same rule

The previous note in this series, "A missing dereference", had `.get()` not dereferencing: an indirect `/Size` went into a `>` comparison as it was and threw `TypeError`. Here it goes the other way: `[]` already dereferenced once, and `.get_object()` dereferences a second time — the first gives `None`, and the second can only report that `'NoneType' object` has no `get_object` attribute.

`PdfObject.get_object()` defaults to `return self`, so one dereference too many never shows on a normal object: there is no dangling reference in the tests, and that line is simply written for nothing. It shows only in the cell where the first dereference gives `None`. Seeing `d[k].get_object()`, one question is enough: could this `d[k]` be `None`?

How to scan: every line in the diff with `].get_object()` or `).get_object()` — look back at whether the resolved value came from `[]` or from `.get()` / `raw_get()`. The former is already dereferenced and should not be dereferenced again; the latter needs it.

**`[]` has already dereferenced; doing it again is a no-op on a normal object and `None.get_object()` on a dangling reference.**

The comment went out in #4662's conversation on the evening of 12-18 with three findings written together — this one, plus the form text-state leak and a pure-vector form being fully re-parsed on every `Do`. As of 12-20, the PR is still at `fc672153`: the author has asked for another review twice, the maintainer added a few remarks on 12-19 (function names starting with a verb, whether the tests could reuse a regular-mode example, a nearly-500-line change being easier to stall), and the three defects have no reply yet.
