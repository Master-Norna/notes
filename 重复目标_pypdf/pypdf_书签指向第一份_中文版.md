# 合并 PDF 后，第二份书签为什么指向第一份

用 `PdfWriter.append()` 合并两份都含同名目标的 PDF，第二份文档的链接和书签可能仍指向第一份。[#4732](https://github.com/py-pdf/pypdf/issues/4732) 报告的 LaTeX 场景就是 `section.1`、`page.1` 在每份文档重复；issue 中 append 同一 GeoTopo 两次时，第二份 480 个命名链接和 35 个书签都落到第一份。当前 [#4733](https://github.com/py-pdf/pypdf/pull/4733) 的 head `2ee5875` 已修普通 append 的 name tree 碰撞，但 `PdfWriter(clone_from=...)` 先保留旧 catalog `/Dests` 时，第二份链接仍指向第 0 页。截至 2027-01-02，PR 仍 open。

## 同名目标有两套存放地

PDF 里，旧式 catalog `/Dests` 是直接字典，`/Names/Dests` 是 name tree。pypdf 读取 named destinations 时，`_get_named_destinations_tree()` 先看 catalog `/Dests`，只有它不存在才看 `/Names/Dests` (`_doc_common.py:559-574`)。因此，一份文档同时保留两套入口时，`reader.named_destinations` 以旧字典为准。

探针里，旧式键是 `NameObject`，新式键是 `TextStringObject`，但它们在 `named_destinations` 中都显示为 `'/section.1'`。`destination` 是 `[page_ref, /Fit]`：旧式写法把它挂在 catalog 的 `/Dests` 字典下，新式写法则挂在 `/Names/Dests` 的 `/Names` 数组里。pypdf 为兼容旧文档，会识别这两种写法；写入时只检查后一种对象，就会漏掉前一种。看到同一个名字，并不说明两套树已经被统一处理。

写入端的判断却只看新 name tree。#4733 在 `_merge__process_named_dests()` 里用 `"/Names" in self._root_object` 和 `get_named_dest_root()` 判断碰撞 (`_writer.py:3201-3203`)。`clone_from()` 只克隆根字典 (`_writer.py:1381-1411`)，旧 `/Dests` 留在根上；之后 `get_named_dest_root()` 在 writer 缺少 `/Names` 时创建 `/Names/Dests` (`_doc_common.py:466-495`)，所以合并后会同时看到两套键。读与写于是拿到了不同的索引。

可迁移的判据是：同名目标先统一到同一份索引，再决定重命名还是显式目标。

![读取端优先 catalog /Dests，写入端碰撞检查只看 /Names/Dests；普通 append 被重写为第 5 页，clone_from 的旧 /Dests 路径仍解析到第 0 页](assets/fig1_two_indexes.png)

## 显式目标避开名字冲突

name tree 的键必须唯一，不能直接再塞一份同名项。#4733 选择把后续文档内部的引用改成显式目的地数组，而不是生成新名字；issue 里的另一种思路是重命名并同步所有引用。当前 head 实现的是显式数组这条路。

显式数组直接带着页面引用和 `/Fit`，读取时不经过名字查找。第一份文档的名字仍指向第一份页面，第二份文档的链接和书签则指向合并后的正确页面。重命名则要同步 outlines、annotations 和 action 里的引用，改动面更大。

显式数组只处理第二份文档内部的引用。其他文档如果仍通过 `/section.1` 访问合并后的文件，这个名字仍属于第一份，不能指望它自动指向第二份；这是 issue 里显式目标方案的取舍。

## 最小复现

探针造两份各三页的文档，名字统一为 `/section.1`：第一份目标是第 0 页，第二份目标是第 2 页。合并后第二份链接应落在第 5 页。下面数字都是“第二份链接解析后的页码”；五组结果都可由同一个脚本重跑，不需要准备外部 PDF：

| 情形 | base `94bc845c` | head `2ee5875` |
| --- | ---: | ---: |
| 两份新 name tree，普通 append | 0 | 5 |
| 第一份旧 `/Dests`，普通 append | 0 | 5 |
| 第一份旧 `/Dests`，`clone_from` 后 append | 0 | 0 |
| 第二份旧 `/Dests`，普通 append | 0 | 5 |
| 两份旧 `/Dests`，`clone_from` 后 append | 0 | 0 |

只检查“name tree 里没有重复键”不够：结构可能合法，链接却仍指向旧页面。复现时要同时读第二份链接的原始 `/Dest` 和最终页码，还要检查第一份目标没有被覆盖。

在 head 的普通 append 路径里，链接是显式页面数组，根字典只有 `/Names`；两个 `clone_from` 案例则同时保留 `/Names` 和 `/Dests`，第二份 `/Dest` 仍是 `'/section.1'`。

探针同时打印 `raw` 和 `page`：普通 append 的 `raw` 是页面数组、`page=5`；`legacy_clone` 的 `raw='/section.1'`、`page=0`。这两个案例的名字能被 reader 找到，但指向第一份文档。两份都旧 `/Dests` 时结果相同，说明关键条件是 writer 已保留旧字典，而不是第二份新 name tree 单独造成的。

`legacy_clone` 的预期始终是第 5 页。base 与 head 在这两个案例上结果相同，所以这是 PR 没覆盖到的既有路径，不是 #4733 新引入的回归。

## 重写分支为什么没接上

#4733 的做法是：碰撞时不重复写 name tree，而是把 `named_dest_collisions[title]` 记成显式目标；克隆 outlines 和 annotations 时，把 `/Dest` 或 `/A /D` 换成这个数组 (`_writer.py:3227-3240`、`3459-3495`、`3654-3680`)。

`legacy_clone` 没进入这个分支，因为 `is_collision` 的条件为假：写入端只在新 name tree 里找同名项，reader 却从旧 `/Dests` 找到了它。链接保留名字，读回时又被旧字典解析到第 0 页。

这条路径不需要手写同时包含两套键的 PDF：第一份旧文档只使用 catalog `/Dests` 这一种目标存放方式，`clone_from()` 保留它，合并后 pypdf 自己创建 `/Names`。复现的是库产生的状态。

## 测试与复现

当前 head 的 `tests/test_writer.py -k named_destination` 实跑为 **59 passed, 365 deselected**。新测试覆盖普通碰撞、间接对象和页面子集，没有这个 `clone_from` 加旧 `/Dests` 的组合。

测试与探针覆盖的输入状态不同：普通合并用例不会自动保留 `clone_from` 的旧根字典。要覆盖这条路径，测试需要先构造旧 `/Dests` 文档，再执行 `clone_from` 和 append，最后读回第二份链接。这样，测试既能发现普通碰撞是否被重写，也能发现旧字典是否仍被读取；只看其中一项，都可能把错误的页面当成正常结果。

还用上游 [resources/example.pdf](https://github.com/py-pdf/pypdf/blob/2ee5875ace91e2048d1b938620f4810e94206499/resources/example.pdf) 复核了一次：旧文档暴露 `/h.k8kqc8625erp` → 第 0 页，第二份同名目标 → 第 2 页；`clone_from` 后合并成 4 页，第二份链接仍解析到第 0 页。这个样本与合成矩阵指向同一个分叉。

再看两份较大的资源。`issue-604.pdf` 有 137 页，append 两次后 base 的第二份有 64 处注解页码与预期不符，head 为 0；第二份 77 个大纲也全部平移 137 页。`pdflatex-outline.pdf` 的第二份注解不匹配从 1 处变 0。

在 57 份 resources 中，54 份可正常单次 append 的输出哈希两边相同；3 份加密文件两边都报 `FileNotDecryptedError`。双次 append 只有 4 份输出变化。

另用同一探针做独立断言，并在测试启动时核对 `pypdf.__file__`：base 上“普通 append 应到第 5 页”失败（实际 0，`1 failed, 2 passed`），head 为 `3 passed`。这样红绿对照不会被 pytest 从测试目录误 import head 掩盖。

在 Note 仓库根目录运行探针；base 是当前 PR base `94bc845c` 的 detach 工作树：

```powershell
$base = 'E:\项目\Note\.草稿\4733\base-94bc'
$head = 'D:\Open-sourse\pypdf\wt\r14-4733'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B 重复目标_pypdf\probe_4733.py
$env:PYTHONPATH = $head
python -B 重复目标_pypdf\probe_4733.py
```

第一行应打印对应工作树下的 `pypdf/__init__.py`，避免误 import site-packages 的另一个 pypdf。两份输出中，`names_append` 从 `page=0` 变成 `page=5`，而 `legacy_clone` 两边都是 `page=0`。

相关测试则在 head 工作树运行：

```powershell
Set-Location $head
python -B -m pytest tests/test_writer.py -k named_destination -q -p no:cacheprovider -p no:pyvista
```

上游：`py-pdf/pypdf`，[#4733](https://github.com/py-pdf/pypdf/pull/4733)，父提交 [`94bc845c`](https://github.com/py-pdf/pypdf/commit/94bc845ca04d1cf417a27fecad2a6352a4d71d2a)，当前 head [`2ee5875`](https://github.com/py-pdf/pypdf/commit/2ee5875ace91e2048d1b938620f4810e94206499)；PR open，尚无合并提交。
