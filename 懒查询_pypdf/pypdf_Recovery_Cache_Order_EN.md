# The page count is right, the table is wrong: a swapped tuple in pypdf's recovery cache

`xref[58][2] == 0`. 58 is an offset in the file and 0 is a generation number; the two values traded places in the cache, and the page count stays 1 and the test stays green.

This PR fixes the robustness of two xref reads: a negative offset no longer crashes `seek`, and a rebuilt index stops using the old iterator. The second holds. The first lands in the recovery cache, which is what turned this tuple up.

## The cache and the unpacking

[#4619](https://github.com/py-pdf/pypdf/pull/4619) fixes a crash caused by a negative offset. An xref entry reads `-000003773`, `seek(-3773)` raises `ValueError: negative seek value`, and opening the file fails. At line 1205 the PR tests the sign first and then treats the entry as broken:

```python
if offset < 0 and entry_type_b == b"n":
    raise ValueError(f"negative offset {offset}")
```

The exception falls into the `except Exception` at line 1209 and takes the recovery cache: every object's real position gets scanned back out of the file.

The recovery cache looks like this (`pypdf/_reader.py:1091`):

```python
cache[object_number] = (object_start, generation_number)
```

The key is the object number and the value is `(offset, generation)`. The existing test `test_load_recovery_cache` (`tests/test_reader.py:3201`) asserts exactly that order: `{1: (10, 0), 2: (30, 0), 3: (42, 1)}`.

`_find_pdf_objects()` builds the cache: it looks through the bytes for `number number obj` and takes the first hit per object number. First-hit-wins is the existing recovery strategy and this patch leaves it alone. It serves the case where the xref table is broken and the object bodies are still there: when the table cannot be read, scan the file once and record where each object sits. A negative offset is exactly that kind of broken table.

## The unpacking is backwards

The place that consumes the cache (line 1229) reads:

```python
generation, offset = recovery_cache[num]
entry_type_b = b"n"
```

The order is reversed. The real value is `(58, 0)`, which unpacks to `generation=58` and `offset=0`, so `xref[58][2] = 0`: the xref grows a generation 58 out of nothing, and generation 0 loses object 2.

The other cache, `_get_object_recovery_offset()`, does not have this problem: its key is `(object number, generation)` and its value a single offset, with no tuple unpacking step. Two caches on the same file object, one that can go wrong and one that cannot; the difference is the shape of the value.

This did not come from #4619. The order was already reversed in #3887 (`b5fc5aa7`); #4619 only lets a negative offset walk into this branch as well, which exposed a problem that was already there.

## Why the test stayed green

`reader.pages` is lazy. When it fetches the page tree it reads by the `(2, 0)` in the reference: `xref[0][2]` is 0, `seek(0)` lands on `%PDF-1.7`, the object header does not match, and it raises `PdfReadError: Not matching, we parse the file for it`.

`get_object()` catches the exception and switches to `_get_object_recovery_offset(2, 0)`. That is **another cache**, keyed by `(object number, generation)`, and one scan of the file gets the object back. Once found, the correct offset is written into `xref[0][2]` and the read continues.

The page count is 1, the warning is there, and both things that `test_read_standard_xref_table__negative_offset` asserts hold. A single on-demand scan repaired the error in passing.

For a user the error only surfaces on an incremental write-back: reading through and extracting text both work, and only when objects are cloned into a new file by xref does the page tree point at the wrong object.

## Swap in a consumer that does not load lazily

Create a reader, never touch `pages`, and go straight to:

```python
writer = PdfWriter(reader, incremental=True)
```

Incremental mode assumes the reader's xref can be trusted and does no per-object validation, which is exactly why it works as a probe.

A plain `append()` rebuilds the object table and cannot show an xref error; incremental mode moves objects one by one, and only that exposes the "take the largest generation" step.

The writer gets 0 pages. The incremental clone picks the largest generation across all xref entries containing the object number (`_writer.py:1393` onward):

```python
generation = max(
    (generation for generation, entries in reader.xref.items() if object_id in entries),
    default=0,
)
```

The comment says generations only increase when an object number is reused, so the largest one is the version the reference points at. In this file the largest generation is the bogus record 58. Fetching by 58 yields `/Catalog`, not `/Pages`.

The reference itself says `(2, 0)`, but the writer looks it up by the keys in the xref. It bypasses "fetch by reference", the path that repairs itself, and reads the bogus record straight out of the table.

Swap the two names in memory only, without touching the source:

```python
return {k: (g, o) for k, (o, g) in orig(self, buf).items()}
```

Same reader, the writer gets 1 page and object 2 is `/Pages`. That pins the cause to this tuple.

## The fix and the check

The caller unpacks as `(offset, generation)`. A regression test should not assert the page count alone: assert the recovered xref entry before anything touches `reader.pages` — which generation object 2 is in, and what its offset is. Close the "the on-demand scan will repair it" path and the error has nowhere to hide.

On this sample the assertions can be written as:

```python
reader = PdfReader(BytesIO(data), strict=strict)
assert reader.xref[0][2] == 58      # the recovered offset, not 0
assert 2 not in reader.xref[58]     # no generation invented out of nothing
assert len(reader.pages) == 1
```

Neither of the first two lines is in the original test. They do not depend on the lazy lookup; what they read is the table itself.

No new sample is needed. The one-page fixture inside `test_read_standard_xref_table__negative_offset` (`tests/test_reader.py:4244`) is the trigger: object 2's xref entry reads `-000003773`, so the negative-offset branch runs. Its page-count assertion happens to take the self-repairing lazy path.

## A lazy lookup only pushes the error later

The error happens at open time, surfaces the first time an object is really read, and a test usually reads `pages` first — the masking happens before the assertion.

Errors of this kind share a shape: two values of the same type in one tuple, with the order agreed only at the two places that write and read it. With identical types a swap raises nothing; it just computes the wrong thing. Offset and generation are both integers, which fits the shape exactly; coordinates, width and height, start and end do too.

Use a consumer that does not load lazily as the probe: an incremental writer, a direct `get_object()`, writing the object out. None of them takes the self-repairing path, so what they read is what the table says.

The assertion has to move too: put it before the masking happens.

In a one-page file, one tuple's position is enough to separate "it reads" from "it reads right". **`reader.pages` reading correctly does not mean the table is correct**.

The public comment runs to three sentences: the cache stores `(offset, generation)`, and this block unpacks it as `(generation, offset)`; `reader.pages` masks the error, and an incremental writer on a fresh reader gets 0 pages; please swap the unpacking order and assert the recovered entry before touching `pages`.

The comment sits on the new negative-offset branch; the 20 remote checks on the PR head pass, and it waits in the maintainer's hands.
