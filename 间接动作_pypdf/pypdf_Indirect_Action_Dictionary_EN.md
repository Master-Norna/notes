# The action dictionary lives behind an indirect reference, and add_action misreads the type

pypdf opens PDFs and edits PDFs; `PageObject.add_action()` is the standard entry point for attaching an action to a page (an alert on open, and the like). When the action dictionary in a slot (`/O`, `/C`), or a node on an action chain's `/Next`, is stored **as an indirect reference** — a legal form of the PDF object grammar, written that way by several PDF producers — `add_action()` raises:

```
ParseError: The type in a page object's additional-actions key must be a DictionaryObject:
received type IndirectObject.
```

The reported type is the reference's own; the thing it points at is perfectly shaped. In the file it looks like this:

```
/AA << /O 15 0 R >>
...
15 0 obj << /Type /Action /S /JavaScript /JS (app.alert('hi');) >>
```

The `/AA` dictionary may be stored directly; what bites is the inner `15 0`: the action object hangs off its own object and the slot keeps only the reference — the same treatment as the page object itself or a `/MediaBox` array under the object grammar. Slots like `/O` and `/C` are the page object's additional actions (`/AA`) in ISO 32000-2, and the `_actions.py` comment citing §12.6.2 is about the action dictionary that belongs in the slot — the dictionary may be an indirect reference under the object grammar, and the slot gives no exception. Affected: all sixteen releases from 6.15.0 (2026-08-06) — the 6.15/6.16/6.18/6.19/6.20/6.21/7.0 lines — fixed as of 7.1.0 (2026-11-13); upgrade with `pip install -U pypdf`. Read-only files are untouched; the window that bites is "read a file, then add actions to a page" — the ordinary flow of editing an existing PDF. If you stay on an old release and never add actions, upgrading is optional.

## The outer layer resolves, the inner layer does not

`_create_new()` walks `/AA` in two layers, and the careful outer line cannot help the careless inner one. The `/AA` dictionary itself gets an explicit resolution (parent tree `_actions.py:112`, `page["/AA"].get_object()`), but pulling the action value out of it (the `/O`, `/C` slots) goes through `DictionaryObject.get()` — inherited from `dict`, returned as-is (L140):

```python
head = current = additional_actions.get(trigger_name)
if not isinstance(head, DictionaryObject):
    raise ParseError(
        f"The type in a page object's additional-actions key must be a DictionaryObject: "
        f"received type {type(head).__name__}."
    )
```

The asymmetry lives in the class definition (`_data_structures.py:562`): a **subscript** like `page["/AA"]` auto-resolves with `get_object()` after the fetch; `get()` does not. Same class: two guards on the outside (explicit resolution at L112, plus the subscript re-resolution at L127), none on the inside. An action dictionary in a file is no different from a page object or a `/MediaBox` array — everything can be an indirect reference, and the PR author says so: not a hand-crafted file, several producers write it this way.

![Every pointer lands on the right dictionary: L112/L127 follow the reference, the L140/L150 get() calls receive the reference itself, and the null chain tail is pulled into the clone walk by the subscript until the next round's bare L445 read breaks — after the fix, each bare pick gets a get_object() and the error reports the pointed-at type](assets/indirect-access.png)

## Two faces of the lie

Same bare pick, two entries. If the trigger slot itself is an indirect reference, the `isinstance` above fails: ParseError. If a `/Next` node on the action chain is an indirect reference (`current.get("/Next", None)` at L150), `IndirectObject` is a subclass of neither `ArrayObject` nor `DictionaryObject`, so L156 is a TypeError:

```
TypeError: An action dictionary's Next entry must be an Action dictionary or an array of
Action dictionaries: received type IndirectObject.
```

When `/Next` is an array, the tail element (L168) is also picked bare. Three shapes, the pointed-at object is always the right action dictionary, and the error message always reports the reference's own type — the first reaction of anyone reading it: "isn't a reference a legal shape?" The two errors also separate by shape: ParseError means the reference hangs on the trigger slot itself; TypeError means the slot is stored directly and the chain had to walk to the reference node — where the error fired, there the reference hangs.

For four and a half months it never appeared in main's test suite: none of the file's thirteen test functions constructs an indirect action (`_add_object` and `IndirectObject` together, zero occurrences); everything built in pure memory is a stored-direct dictionary, so the bare pick's assumption held from the factory.

## The second crack behind the door

With the first one fixed and append able to walk the chain to its end, one touch of `PdfWriter.add_page()` explodes the clone path — `DictionaryObject._clone()`'s own `/Next` walk. The walk's entry condition is wide: when a dictionary is cloned, if some key's value is an indirect reference that resolves to a dictionary with a compatible `/Type`, the whole chain is cloned node by node into the target document. Then it makes two assumptions.

First, that `cur_obj.indirect_reference` can be read bare (L445) — it is only a bare annotation on the class (`_base.py:60`, no assignment); if an instance does not have it, it does not have it. The new action that add_action appends is a dictionary built directly in memory, without a reference, and when the walk reaches it: `AttributeError`. The `clon.indirect_reference` at L462 is the same: for a source without a reference, `_reference_clone` returns the direct clone as-is, and it breaks before the write-back to the chain.

Second, that the walk is bounded. Fetching the next node is a subscript (L468), which auto-dereferences; the chain tail is `NullObject`, not `None`, the loop continues, and the next round L445 breaks again. This shape **does not need to go through add_action**: in a file whose `/Next` chain ends in null, a plain `add_page()` reports `'NullObject' object has no attribute 'indirect_reference'`, and 6.x carries it. Meanwhile the first shape is **unreachable** in 6.x — add_action breaks first and the user never reaches add_page: that face of the second crack hides behind the first, turning up only after the first is fixed.

## The fix reads; the document structure stays

`_actions.py` +6/−6: the trigger value, `/Next`, and the array tail each get one `get_object()`; the shape check moves after the resolution, and the error message from now on reports the **actual type of the pointed-at object**. A genuinely bad value (a `NameObject`, say) is still itself after resolution, and the error is unchanged to the character. The class definition's asymmetry — subscripts auto-resolve, `get()` does not — is kept as-is: what was fixed is the `get_object()` calls the caller side missed, not the class.

The foreshadowing is in `head`: the resolved dictionary is not written back into `/AA`; the original indirect reference is kept — writing it back would be inlining. The fix reads; the document structure stays.

The clone path +8/−3: a defensive `getattr` read; the clone keeps a reference when it has one and stores the clone body directly when it does not; when the next node is not a dictionary, stop — `NullObject` no longer enters the loop.

## Why it hid for four and a half months

The actions module shipped on 2026-06-24 (#3552). It merged the day after the 6.14 line's last release (06-23, when `_actions.py` did not exist yet), and the next release, 6.15.0, was not cut until 08-06; all sixteen versions after that carry it, tag files checked one by one. The entire history of `_actions.py` is three commits: the birth, the 09-15 migration of `add_js`, and this fix. The test suite never constructs indirect actions, and nobody checked whether the error message's `received type` reports the pointed-at object or the reference itself — each blind spot owes a paragraph.

Review went from CHANGES_REQUESTED on 11-09 to approval on 11-11, with two rounds of substantive discussion: the head/current split (the merged-assignment style would write the resolved dictionary back into `/AA`, inlining the reference; the regression assertion is exactly "after append, still an `IndirectObject`"); the two shapes of the clone walk, with and without a reference. One rework round in between simplified the resolution, deleted a redundant type declaration, and wrote the clone's stopping condition as an explicit check. The fix is in 7.1.0, 7.1.1, and 7.2.0.

## Reproduction

The project is in `间接动作_pypdf/action_indirect_demo/`; `python -B run.py --test` takes about 5 seconds: four cases, each run in a subprocess against the before and after snapshots (Windows, Python 3.12.14); the two snapshots (parent commit / merge commit) carry only the 60 files of the `pypdf/` package each, and the subprocess asserts at startup that `pypdf.__file__` lands inside vendor — whether pypdf is installed locally does not affect the conclusion. The indirect shape of a real file takes no hand-crafted bytes: the library's own `writer._add_object()` plus one write-and-re-read builds it, in the same shape as the `/O 15 0 R` in the demo. `--json` dumps the eight cells at once; the before column of the table is the error message verbatim.

| case | shape | before (parent commit) | after (merge commit) |
| --- | --- | --- | --- |
| indirect trigger slot | `/O` is a reference | ParseError (reports IndirectObject) | passes, `/O` still a reference |
| indirect `/Next` node | reference mid-chain | TypeError (same as above) | passes, the three-node chain survives `add_page` end to end |
| null chain tail | reference + null tail, no add_action | AttributeError (NullObject has no indirect_reference) | passes, re-read still null |
| bare NameObject value | `/O` directly stored as `/xyzzy` | ParseError (reports NameObject) | same, to the character |

The two tests added upstream (pure BytesIO construction, no sample files) were run separately against the fixed snapshot; both pass.

Upstream: `py-pdf/pypdf`, [#4373](https://github.com/py-pdf/pypdf/pull/4373), parent commit [6d4a358d](https://github.com/py-pdf/pypdf/commit/6d4a358dacececb9cfdf7bd67d0cad29a1ee4ca0), merge commit [757b0fba](https://github.com/py-pdf/pypdf/commit/757b0fba5d008d8bd568b3b155e85894a272c544).
