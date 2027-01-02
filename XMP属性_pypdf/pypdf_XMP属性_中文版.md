# pypdf 的 XMP setter：属性写在第三份 rdf:Description 上，它只清第一份

XMP 里，同一个属性可以写成 `rdf:Description` 的子元素，也可以写成它的 XML 属性。pypdf 的单值读取器（`xmp:CreatorTool` 之类）早就认属性形态，但 bag、sequence、language alternative 这三组读取器遇到属性节点会抛 `AttributeError: 'Attr' object has no attribute 'getElementsByTagNameNS'`。[#4769](https://github.com/py-pdf/pypdf/pull/4769)（`BUG: Handle attribute-encoded XMP properties in bag, sequence, and lang-alt accessors`）先把它们补上；读得出来之后，写回去的问题露了出来：Acrobat Distiller 5 写出的 XMP 有三份 `rdf:Description`，`dc:title` 和 `dc:creator` 在第三份上，而 setter 只从第一份里清旧值。设完新值再读，旧值还在。

## 属性写法和元素写法

`get_element()` 交出两样东西：某份 `rdf:Description` 上同名的属性节点，以及它下面同名的子元素。`_get_single_value()` 里早就有 `element.nodeType == element.ATTRIBUTE_NODE` 的分支，所以单值的属性形态一直读得出来。`_getter_bag()`、`_get_seq_values()`、`_get_langalt_values()` 直接把 `element` 交给 `_generic_get()`，而 `_generic_get()` 用 `element.getElementsByTagNameNS(...)` 找 `rdf:Bag`、`rdf:Seq`、`rdf:Alt` 容器；`Attr` 节点没有这个方法。

三类属性在 XMP 里通常长成子元素：`dc:title` 是 `rdf:Alt` 里一条 `xml:lang="x-default"` 的 `rdf:li`，`dc:creator` 是 `rdf:Seq`，`dc:subject` 是 `rdf:Bag`。Distiller 5 把同样的名字直接写成 `rdf:Description` 的 XML 属性，读取端就得先认这种形态。`get_element()` 的名字取得宽：它在每份 `Description` 上先交同名的属性节点，再把 `desc.getElementsByTagNameNS(namespace, name)` 的结果逐个交出，嵌在结构值里的同名元素也在其中；所以删的时候只看 `parentNode is desc` 的直接子元素。

[#4768](https://github.com/py-pdf/pypdf/issues/4768) 里记的报错就停在这一行：

```text
File "pypdf/xmp.py", line 524, in dc_title
    return self._get_langalt_values(DC_NAMESPACE, "title")
File "pypdf/xmp.py", line 383, in _get_langalt_values
    alts = element.getElementsByTagNameNS(RDF_NAMESPACE, "Alt")
AttributeError: 'Attr' object has no attribute 'getElementsByTagNameNS'
```

issue 里的合成样例是一只 `rdf:Description` 上写了 `dc:title`、`dc:creator`、`dc:date`、`dc:subject` 四个属性；期望读出 `{"x-default": "Attr Title"}`、`["Attr Author"]`、`[datetime(2024, 5, 6, 7, 8, 9)]`、`["Attr Subject"]`。在 base `16acf041` 上，`dc_title`、`dc_creator`、`dc_subject` 三个读取全抛上面那个 `AttributeError`。`dc:date` 在 `_get_seq_values()` 里走同一个属性分支，转换器把 `2024-05-06T07:08:09Z` 变成 `datetime(2024, 5, 6, 7, 8, 9)`；测试把它和另外三个值放在一起断言。

第一笔 `188548ee` 给三组读取器各加了属性节点分支：bag 与 seq 把 `nodeValue` 当作单个元素放进列表，lang-alt 把它放进 `"x-default"`。作者列了 5 份此前抛 `AttributeError` 的真实文件，修后都能读出 `dc_title`、`dc_creator`。

## 三份 rdf:Description

XMP 允许一个文档里有多份 `rdf:Description`，读者把它们合起来看。`get_element()` 遍历 `rdf_root.getElementsByTagNameNS(RDF_NAMESPACE, "Description")` 的每一份，对每份先看属性、再看子元素；同一个属性名可以在多份里重复出现，读取器不区分来源，按文档顺序把值逐个收下。Distiller 5 的写法把 `dc:title`、`dc:creator` 放在第三份的 XML 属性里，前两份各放别的。

PDFBox 语料里带 `dc:*` 属性的 XMP 有 250 份，其中 240 份不止一份 `rdf:Description`；属性名落在 bag、sequence、language alternative 那一类（`dc:title`、`dc:creator`、`dc:subject` 等 11 个）的有 14 份。数字是这样来的：逐份取 PDF 的 `/Metadata` 流，用 `minidom` 数 `rdf:Description` 的份数与落在 DC 命名空间上的属性名，再把属性名是那 11 个之一的挑出来。拿 `PDFBOX-4753-0.pdf` 说，它有三份 `rdf:Description`：第一份挂 `pdf:*` 属性，第二份挂 `xap:*` 属性，第三份上是 `dc:creator='DPV/AM'`、`dc:title='Algemeen ambtsbericht Angola'`、`dc:description='oktober 2003'`，`xmlns:dc` 也只在第三份上声明。

![PDFBOX-4753-0 的三份 rdf:Description：读端遍历全部三份、值在第 3 份的 dc 属性里；旧 head 的 setter 只清第 1 份，读回 dc_title 仍是旧标题、dc_creator 混着 ['NEW CREATOR', 'DPV/AM']；head 的 _remove_property() 清所有 about 相同的 Description 后，三项都是新值](assets/fig1_three_descriptions.png)

## setter 只清第一份

写侧四个 setter（单值、bag、seq、lang-alt）都先取 `desc = self._get_or_create_description()`，再在那一份上删同名子元素，然后把新值挂到这一份上。base 里只有 `_set_single_value()` 顺手删同名属性（`xmp.py:728-729`），bag、seq、lang-alt 三个 setter 只删子元素、把属性留在原处；issue 的描述点了这一条，第一笔 `188548ee` 同时给那三个 setter 补上了删属性的三行。到旧 head `2fb51886` 为止，清理仍只发生在 `desc` 那一份上。`_get_or_create_description()` 返回第一份 `rdf:about=""` 的 `rdf:Description`（base `pypdf/xmp.py:685`，head `:692`）。

在 `2fb51886`（读路径已修、写路径未改的旧 head）上，对 `PDFBOX-4753-0.pdf` 做 `dc_title = {"x-default": "NEW TITLE"}`、`dc_creator = ["NEW CREATOR"]`、`dc_subject = ["NEW SUBJECT"]`，新的子元素挂在第一份，第三份的属性原封不动。再读时两个读法分道：`dc_creator` 的列表把两份都收进来，得 `['NEW CREATOR', 'DPV/AM']`；`dc_title` 按语言键覆写 `"x-default"`，文档顺序里后到的第三份旧属性把第一份的新值盖回去，读出来还是 `Algemeen ambtsbericht Angola`。

两段合成的 XMP 更小：第一份只有 `xmp:CreatorTool`，第二份的属性里写 `dc:title="Old Title"`、`dc:creator="Old Author"`、`dc:subject="Old Subject"`。在 `2fb51886` 上设完三样新值后，`dc_creator` 是 `['NEW CREATOR', 'Old Author']`，`dc_subject` 是 `['NEW SUBJECT', 'Old Subject']`，`dc_title` 仍是 `Old Title`。14 份真实文件都是这个结果。

三棵树的读数放在一张表里：

| 合成两段 XMP | base `16acf041` | 旧 head `2fb51886` | head `a9fc8b01` |
| --- | --- | --- | --- |
| 设值前 `dc_creator` | `AttributeError` | `['Old Author']` | `['Old Author']` |
| 设新值后 `dc_title` | `AttributeError` | `Old Title` | `NEW TITLE` |
| 设新值后 `dc_creator` | `AttributeError` | `['NEW CREATOR', 'Old Author']` | `['NEW CREATOR']` |
| 设新值后 `dc_subject` | `AttributeError` | `['NEW SUBJECT', 'Old Subject']` | `['NEW SUBJECT']` |

## 清全部匹配的 Description

2027-01-01 10:19Z 的[行内评论](https://github.com/py-pdf/pypdf/pull/4769#discussion_r5115997399)指出：要按 `about` 清掉所有匹配的 `Description`，不能只清返回的第一份。可迁移的判据是：读端把 `about` 相同的 `Description` 合起来读，写端也要按同一份集合去删；只改读取时返回的那一份，旧值会从别份回来。作者 2027-01-02 00:23Z 的回帖认下这一点；同一天的 `a9fc8b01` 抽出 `_remove_property(namespace, name, about_uri="")`，遍历每一份 `rdf:about` 匹配的 `Description`，对每份调用 `_remove_direct_child_elements()` 并 `removeAttributeNode()`；四个 setter 都改用它，docstring 写的是「from every rdf:Description matching about_uri」。`_remove_direct_child_elements()` 只删 `parentNode is desc` 的同名子元素，结构值里嵌套的同名元素不动；属性用 `getAttributeNodeNS()` 找到再删。

新增的 `test_xmp_setter_removes_attribute_across_multiple_descriptions` 放了四份 `Description`，三份 `rdf:about=""`、一份 `rdf:about="urn:other"`，断言 `urn:other` 那份的 `dc:creator` 保留，清空后 `dc_title`、`dc_creator`、`dc_subject` 都读到空。另一条 `test_xmp_attribute_encoded_bag_seq_and_langalt_properties` 断言属性形态读出的四个值，以及更新后重读、清空后重读。

四个 setter 的清理代码一模一样，改的只是删除范围：旧代码清 `desc` 一份，现在清所有 `about` 相等的份。写新值的位置没动，仍是 `_get_or_create_description()` 返回的第一份；其它份的旧属性清掉之后，读取器走完整棵树时只剩这一个值。`about_uri` 默认空串，四个 setter 都不传参，匹配的就是 `rdf:about=""` 的那几份，`urn:other` 那种别的资源不会被动到。整个 PR 落在 2 个文件上，+130/−20。

head `a9fc8b01` 上，同样的合成探针三项读数全是新值；那 14 份真实文件设完新值后旧值残留的计数从 14 降到 0。

## 没动的一处：unbound prefix

真实文件设完之后，`_update_stream()` 把新的 `dc:title` 元素写进第一份 `Description`，而 `xmlns:dc` 只在第三份上声明过；这份 XML 再解析时报 `ExpatError: unbound prefix`，pypdf 侧包成 `PdfReadError: XML in XmpInformation was invalid: unbound prefix`。`2fb51886` 与 `a9fc8b01` 上都一样，拿 `PDFBOX-4753-0.pdf` 实测，报错位置都在 `line 1, column 525`，毛病在前缀声明与序列化那一层，不归这次评论的「清哪一份」管。

## 怎么复现

探针 `XMP属性_pypdf/probe_4769_xmp.py` 不带参数时跑合成两段 XMP，带 PDF 路径时读那份文件的 `/Metadata`。在 Note 仓库根目录：

```powershell
$base = 'D:\Open-sourse\pypdf\wt\r14-base'
$old  = 'D:\Open-sourse\pypdf\wt\r14-4769-old'
$head = 'D:\Open-sourse\pypdf\wt\r14-4769'
$real = 'D:\Open-sourse\pypdf\.yan\corpus\x\batch1\PDFBOX\PDFBOX-4753-0.pdf'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $old
python -B XMP属性_pypdf\probe_4769_xmp.py $real
$env:PYTHONPATH = $head
python -B XMP属性_pypdf\probe_4769_xmp.py $real
```

在旧 head 上，输出停在 `after set (in memory): {'dc_title': {'x-default': 'Algemeen ambtsbericht Angola'}, 'dc_creator': ['NEW CREATOR', 'DPV/AM'], 'dc_subject': ['NEW SUBJECT']}`；在 head 上三项都是 `NEW …`。base 上三项直接是 `AttributeError`。合成探针不传参数时同样三态：base 是 `AttributeError`，旧 head 是 `Old Title` / `['NEW CREATOR', 'Old Author']`，head 是 `NEW TITLE` / `['NEW CREATOR']`，与上表一致。

`scan_stale.py` 把那 14 份文件逐个设新值并统计旧值残留：`2fb51886` 是 `files=14 stale=14`，`a9fc8b01` 是 `files=14 stale=0`。它读的是上面那次语料扫描的底账 `xmp_scan_pdfbox.jsonl`（250 行，一行一份带 `dc:*` 属性的文件）。head 的测试：

```powershell
Set-Location $head
python -B -m pytest tests/test_xmp.py -q -p no:cacheprovider -p no:pyvista -m "not enable_socket"
```

结果 `84 passed`（2027-01-02 本地跑；另有 4 条失败要 `sample-files` 里缺失的样本、9 条 deselect）。新增的两条测试 `test_xmp_attribute_encoded_bag_seq_and_langalt_properties` 与 `test_xmp_setter_removes_attribute_across_multiple_descriptions` 都在其中，`-k "attribute_encoded or setter_removes"` 在 head 上为 2 passed。

上游：`py-pdf/pypdf`，[#4769](https://github.com/py-pdf/pypdf/pull/4769)，[#4768](https://github.com/py-pdf/pypdf/issues/4768)，父提交 [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48)，当前 head [`a9fc8b01`](https://github.com/py-pdf/pypdf/commit/a9fc8b013ba4b9d0ad436fa2d18b98615249a225)；PR open，尚无合并提交。
