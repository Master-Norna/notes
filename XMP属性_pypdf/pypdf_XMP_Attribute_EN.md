# pypdf's XMP setter: the property sits on the third rdf:Description, and it only clears the first

In XMP, the same property can be written as a child element of `rdf:Description` or as an XML attribute on it. pypdf's single-value accessors (like `xmp:CreatorTool`) have long accepted the attribute form, but the bag, sequence and language-alternative accessors throw `AttributeError: 'Attr' object has no attribute 'getElementsByTagNameNS'` when they meet an attribute node. [#4769](https://github.com/py-pdf/pypdf/pull/4769) (`BUG: Handle attribute-encoded XMP properties in bag, sequence, and lang-alt accessors`) adds that first; once reading works, the writing problem surfaces: XMP written by Acrobat Distiller 5 has three `rdf:Description` elements, `dc:title` and `dc:creator` are on the third, and the setter clears old values only from the first. Set a new value and read it back: the old value is still there.

## Attribute form and element form

`get_element()` hands out two things: an attribute node of that name on a given `rdf:Description`, and child elements of that name under it. `_get_single_value()` has long had the `element.nodeType == element.ATTRIBUTE_NODE` branch, so the single-value attribute form always read fine. `_getter_bag()`, `_get_seq_values()` and `_get_langalt_values()` pass `element` straight to `_generic_get()`, which uses `element.getElementsByTagNameNS(...)` to find the `rdf:Bag`, `rdf:Seq` or `rdf:Alt` container; an `Attr` node has no such method.

These three kinds of property usually appear in XMP as child elements: `dc:title` is an `rdf:li` with `xml:lang="x-default"` inside an `rdf:Alt`, `dc:creator` is an `rdf:Seq`, `dc:subject` is an `rdf:Bag`. Distiller 5 writes the same names directly as XML attributes of `rdf:Description`, so the reading side has to recognize that form first. `get_element()` is named broadly: on each `Description` it hands out the same-named attribute node first, then each result of `desc.getElementsByTagNameNS(namespace, name)`, including same-named elements nested inside structured values; so removal looks only at direct children where `parentNode is desc`.

The error recorded in [#4768](https://github.com/py-pdf/pypdf/issues/4768) stops on this line:

```text
File "pypdf/xmp.py", line 524, in dc_title
    return self._get_langalt_values(DC_NAMESPACE, "title")
File "pypdf/xmp.py", line 383, in _get_langalt_values
    alts = element.getElementsByTagNameNS(RDF_NAMESPACE, "Alt")
AttributeError: 'Attr' object has no attribute 'getElementsByTagNameNS'
```

The synthetic sample in the issue puts four attributes `dc:title`, `dc:creator`, `dc:date`, `dc:subject` on one `rdf:Description`, expecting `{"x-default": "Attr Title"}`, `["Attr Author"]`, `[datetime(2024, 5, 6, 7, 8, 9)]`, `["Attr Subject"]`. On base `16acf041`, `dc_title`, `dc_creator` and `dc_subject` all throw the `AttributeError` above. `dc:date` takes the same attribute branch inside `_get_seq_values()`, where the converter turns `2024-05-06T07:08:09Z` into `datetime(2024, 5, 6, 7, 8, 9)`; the test asserts it together with the other three values.

The first commit `188548ee` adds an attribute-node branch to the three accessors: bag and seq put `nodeValue` into a list as a single element, lang-alt puts it under `"x-default"`. The author listed 5 real files that previously threw `AttributeError`; after the fix all of them read `dc_title` and `dc_creator`.

## Three rdf:Description elements

XMP allows several `rdf:Description` elements in one document, and readers look at them together. `get_element()` iterates over every element returned by `rdf_root.getElementsByTagNameNS(RDF_NAMESPACE, "Description")`, checking attributes first and child elements second on each; the same property name can appear in several, and the accessor does not care where it came from: it collects values in document order. Distiller 5's style puts `dc:title` and `dc:creator` in XML attributes of the third element, with other things in the first two.

Among the PDFBox corpus there are 250 files whose XMP carries `dc:*` attributes, 240 of them with more than one `rdf:Description`; 14 have an attribute name in the bag, sequence, language-alternative class (`dc:title`, `dc:creator`, `dc:subject`, and others — 11 names in all). The numbers come from taking each PDF's `/Metadata` stream, counting `rdf:Description` elements with `minidom`, collecting attribute names in the DC namespace, and selecting those in the 11-name set. Take `PDFBOX-4753-0.pdf`: it has three `rdf:Description` elements; the first carries `pdf:*` attributes, the second `xap:*`, and the third has `dc:creator='DPV/AM'`, `dc:title='Algemeen ambtsbericht Angola'`, `dc:description='oktober 2003'`, with `xmlns:dc` also declared only on the third.

![The three rdf:Description elements of PDFBOX-4753-0: the reader walks all three and the values live in the dc attributes on the third; the old head's setter clears only the first, so dc_title still reads the old title and dc_creator mixes in ['NEW CREATOR', 'DPV/AM']; with head's _remove_property() clearing every Description with the same about, all three come back as the new values](assets/fig1_three_descriptions.png)

## The setter clears only the first

All four setters on the write side (single, bag, seq, lang-alt) first take `desc = self._get_or_create_description()`, then delete same-named child elements on that one, then attach the new value there. In base only `_set_single_value()` also removes a same-named attribute (`xmp.py:728-729`); the bag, seq and lang-alt setters delete child elements only and leave the attribute in place. The issue description points this out, and the first commit `188548ee` adds three lines to remove the attribute in those setters too. Through the old head `2fb51886`, the cleanup still happens only on `desc`. `_get_or_create_description()` returns the first `rdf:Description` with `rdf:about=""` (base `pypdf/xmp.py:685`, head `:692`).

On `2fb51886` (the old head with the read path fixed and the write path not yet), setting `dc_title = {"x-default": "NEW TITLE"}`, `dc_creator = ["NEW CREATOR"]` and `dc_subject = ["NEW SUBJECT"]` on `PDFBOX-4753-0.pdf` puts the new child elements on the first `Description` and leaves the third's attributes untouched. On reading back the two shapes part ways: `dc_creator` collects both into the list, giving `['NEW CREATOR', 'DPV/AM']`; `dc_title` overwrites by language key, `"x-default"`, so the later-in-document-order old attribute on the third element covers the new value on the first, and the value reads `Algemeen ambtsbericht Angola` again.

A synthetic two-block XMP is smaller: the first block has only `xmp:CreatorTool`, and the second's attributes are `dc:title="Old Title"`, `dc:creator="Old Author"`, `dc:subject="Old Subject"`. On `2fb51886`, after setting all three new values, `dc_creator` is `['NEW CREATOR', 'Old Author']`, `dc_subject` is `['NEW SUBJECT', 'Old Subject']`, and `dc_title` is still `Old Title`. All 14 real files give this result.

| Synthetic two-block XMP | base `16acf041` | old head `2fb51886` | head `a9fc8b01` |
| --- | --- | --- | --- |
| `dc_creator` before setting | `AttributeError` | `['Old Author']` | `['Old Author']` |
| `dc_title` after setting | `AttributeError` | `Old Title` | `NEW TITLE` |
| `dc_creator` after setting | `AttributeError` | `['NEW CREATOR', 'Old Author']` | `['NEW CREATOR']` |
| `dc_subject` after setting | `AttributeError` | `['NEW SUBJECT', 'Old Subject']` | `['NEW SUBJECT']` |

## Clearing every matching Description

An [inline comment](https://github.com/py-pdf/pypdf/pull/4769#discussion_r5115997399) at 10:19Z on 2027-01-01 said: clear every matching `Description` by `about`, not only the first one returned. The portable criterion is: if the read side reads the `Description` elements with the same `about` together, the write side must delete from the same set; change only the one the read returns, and the old value comes back from the others. The author accepted this in a reply at 00:23Z on 2027-01-02; the same day's `a9fc8b01` pulls out `_remove_property(namespace, name, about_uri="")`, walks every `rdf:Description` whose `rdf:about` matches, calls `_remove_direct_child_elements()` and `removeAttributeNode()` on each; all four setters use it, and the docstring says "from every rdf:Description matching about_uri". `_remove_direct_child_elements()` deletes only same-named child elements where `parentNode is desc`, leaving same-named elements nested inside structured values alone; the attribute is found with `getAttributeNodeNS()` and removed.

The new `test_xmp_setter_removes_attribute_across_multiple_descriptions` has four `Description` blocks, three with `rdf:about=""` and one with `rdf:about="urn:other"`, and asserts that the `urn:other` block keeps its `dc:creator` while after clearing, `dc_title`, `dc_creator` and `dc_subject` all read empty. The other new test, `test_xmp_attribute_encoded_bag_seq_and_langalt_properties`, asserts the four values read from the attribute form, plus the re-read after updating and after clearing.

The cleanup code in the four setters is identical; only the deletion scope changed: the old code cleared one `desc`, the new code clears every block with an equal `about`. Where the new value is written has not moved, still the first block returned by `_get_or_create_description()`; once old attributes in the others are cleared, the reader walking the whole tree finds only this one value. `about_uri` defaults to the empty string and none of the four setters passes it, so exactly the `rdf:about=""` blocks match, and another resource like `urn:other` is untouched. The whole PR touches 2 files, +130/−20.

On head `a9fc8b01`, the same synthetic probe gives new values for all three; across the 14 real files, the count of files with stale values after setting drops from 14 to 0.

## One thing left alone: unbound prefix

After setting on a real file, `_update_stream()` writes the new `dc:title` element into the first `Description`, while `xmlns:dc` was declared only on the third; parsing that XML again gives `ExpatError: unbound prefix`, wrapped by pypdf as `PdfReadError: XML in XmpInformation was invalid: unbound prefix`. The same happens on both `2fb51886` and `a9fc8b01`; measured on `PDFBOX-4753-0.pdf`, the error sits at `line 1, column 525` in both. The fault is in the prefix declaration and serialization layer, not in the "which block to clear" question this comment was about.

## How to reproduce

With no arguments the probe `probe_4769_xmp.py` in the article folder runs the synthetic two-block XMP; with a PDF path it reads that file's `/Metadata`. From the Note repository root:

```powershell
$base = '<pypdf checkout at 16acf041>'
$old  = '<pypdf checkout at 2fb51886>'
$head = '<pypdf checkout at a9fc8b01>'
$real = '<path to PDFBOX-4753-0.pdf>'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $old
python -B <article-folder>\probe_4769_xmp.py $real
$env:PYTHONPATH = $head
python -B <article-folder>\probe_4769_xmp.py $real
```

On the old head the output stops at `after set (in memory): {'dc_title': {'x-default': 'Algemeen ambtsbericht Angola'}, 'dc_creator': ['NEW CREATOR', 'DPV/AM'], 'dc_subject': ['NEW SUBJECT']}`; on head all three are `NEW …`. On base all three are `AttributeError` outright. With no arguments the synthetic probe shows the same three states: base `AttributeError`, old head `Old Title` / `['NEW CREATOR', 'Old Author']`, head `NEW TITLE` / `['NEW CREATOR']`, matching the table above.

`scan_stale.py` sets new values on the 14 files one by one and counts stale leftovers: `2fb51886` gives `files=14 stale=14`, `a9fc8b01` gives `files=14 stale=0`. It reads the ledger from the corpus scan above, `xmp_scan_pdfbox.jsonl` (250 lines, one per file with `dc:*` attributes). Head's tests:

```powershell
Set-Location $head
python -B -m pytest tests/test_xmp.py -q -p no:cacheprovider -p no:pyvista -m "not enable_socket"
```

Result: `84 passed` (run locally on 2027-01-02; another 4 fail for samples missing from `sample-files`, and 9 are deselected). The two new tests `test_xmp_attribute_encoded_bag_seq_and_langalt_properties` and `test_xmp_setter_removes_attribute_across_multiple_descriptions` are among them; `-k "attribute_encoded or setter_removes"` on head gives 2 passed.

Upstream: `py-pdf/pypdf`, [#4769](https://github.com/py-pdf/pypdf/pull/4769), [#4768](https://github.com/py-pdf/pypdf/issues/4768), parent commit [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48), current head [`a9fc8b01`](https://github.com/py-pdf/pypdf/commit/a9fc8b013ba4b9d0ad436fa2d18b98615249a225); the PR is open, with no merge commit.
