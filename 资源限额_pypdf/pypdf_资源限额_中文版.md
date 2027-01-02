# pypdf 7.3.1：三个资源耗尽修复，限额都落在展开之前

一个 4 MB 的 PDF，`/ToUnicode` 流里塞着 400 万个 `]` 字符。在 pypdf 7.3.0 上提取文本，进程忙了 3.3 秒、内存峰值冲到 298 MB，最后建出来的**映射表是空的**，一条映射都没有。同一个文件放进 7.3.1，23 毫秒抛出 `LimitReachedError`，内存停在 46 MB。

这是 [7.3.1](https://github.com/py-pdf/pypdf/releases/tag/7.3.1)（2026-12-08）三个安全修复里的一个。受影响版本是 7.3.1 之前的一切版本，升级只要一条命令：`pip install -U pypdf`。三个修复里两个配了公开公告：[GHSA-q6rc-4jr6-xr5p](https://github.com/py-pdf/pypdf/security/advisories/GHSA-q6rc-4jr6-xr5p) 对应 `/ToUnicode` 的 CMap（[#4613](https://github.com/py-pdf/pypdf/pull/4613)），[GHSA-qhwx-25gm-r8w7](https://github.com/py-pdf/pypdf/security/advisories/GHSA-qhwx-25gm-r8w7) 对应 named destinations（[#4612](https://github.com/py-pdf/pypdf/pull/4612)）；第三个 outline 修复（[#4610](https://github.com/py-pdf/pypdf/pull/4610)）只有 PR，没单独发公告。

三处补丁都很小，`_cmap.py` 加 33 行、`_doc_common.py` 加 15 行、`_writer.py` 加 24 行，指向的却是同一件事：限额要落在展开之前。

## /ToUnicode：整理阶段没有上限

pypdf 对 `/ToUnicode` 并不是没有防线。`_cmap.py` 里有个 `MAPPING_DICTIONARY_SIZE_LIMIT = 100000`，逐条解析 bfchar/bfrange 映射时，`_check_mapping_size` 数着已建条目，超过 10 万就抛。这道防线一直在。

漏的是它前面那一大段。`prepare_cm` 拿到 `/ToUnicode` 流的原始字节后，先要把它整理成逐行好解析的形状：strip 一次，把 `beginbfchar`、`endbfchar`、`beginbfrange`、`endbfrange`、`<<`、`>>` 各 replace 成带换行的形式（六次全段扫描复制），按 `<` split 成段、逐段找 `>`、切片、去空格、重建，join 回一整块，再 replace 三次，其中 `]` 被换成 ` ]\n `，每一个 `]` 字符都会变成一个换行。整理完，`parse_cm` 再按 `\n` 把它切成行的列表，逐行交给解析。

这一整段整理，在 7.3.1 之前没有任何上限。攻击载荷因此可以这样设计：`/ToUnicode` 流里全是 `]`，没有一条合法的 bfchar/bfrange，`_check_mapping_size` 永远等不到触发（它数的是映射条目，而映射条目是 0），可 `prepare_cm` 已经对这 400 万字节做了十来遍全段扫描和复制，`parse_cm` 又切出一个约 400 万项的行列表。400 万个 `]`，峰值近 300 MB、3.3 秒，换来一张空表。载荷还能更大：`maximum_declared_stream_length` 默认允许 75 MB 的流，800 万个 `]` 实测就是 6.8 秒、552 MB，照这个比例往上走。

\#4613 的修法是在 `prepare_cm` 动手之前先估一笔账。估的正是这次整理将要产生的结构项总数：`<` 的个数决定按 `<` split 出多少段，`]` 的个数决定 replace 之后多出多少个换行、也就是 parse 阶段会切出多少行，`\n` 与 `\r` 是流里本来就有的换行，而 `beginbfchar` 等六个标记各乘二——每次 replace 会在标记前后各插一个换行。加起来超过上限就直接抛，一个字节都不用动：

```python
MAX_CMAP_PREPARATION_STRUCTURAL_ITEMS = MAPPING_DICTIONARY_SIZE_LIMIT * 2 + 64  # = 200064
```

估算本身只是几次 `bytes.count`，对正常字体的 `/ToUnicode`（结构项通常远小于这个数）几乎感觉不到。作者在 #4613 的描述里说，本想顺手把解析也改成更省内存的形式，怕拖慢正常用例，暂缓了，先止血，不改形。

这条路其实修过两次。7.2.0（2026-11-26）的 [#4531](https://github.com/py-pdf/pypdf/pull/4531)（公告 [GHSA-vxwm-8m4v-3m2w](https://github.com/py-pdf/pypdf/security/advisories/GHSA-vxwm-8m4v-3m2w)）处理的是同一堆字节在逐行阶段的毛病：

> too large entries were only rejected after already splitting the input

`parse_bfrange` 原来对每行无上限 `split()`，改成按剩余配额 `maxsplit`；`parse_bfchar` 原来先 split 再数，改成先用空格数估算、只在可能超限时才精确数 token。那一刀管住了逐行解析，可 `prepare_cm` 的整理阶段仍在大限额之外。7.3.1 的 #4613 才把这一刀补上。两刀合起来，才是限额落在展开之前的完整形状。

![/ToUnicode 的整理流程与两道闸：#4613 在 prepare_cm 入口先估结构项，#4531 在逐行解析按配额切分，7.3.1 之前整理阶段无上限](assets/fig1_prepare.png)

## named destinations：数错了粒度

第二处的缺口在计数的粒度。`_get_named_destinations` 遍历名字树，`named_destinations_maximum_entries` 默认 10 万，但旧代码数的是树节点：每进一个节点 `entry_count += 1`。一个叶子节点的 `/Names` 数组里塞了多少对名字，从不计数。

单个数组另有 `array_maximum_element_count`（10 万元素）的上限，可它顶的是一个数组，顶不了多个节点各自顶着上限的累计。一棵 10 叶子、每叶 4.9 万对（9.8 万元素，卡在数组上限之下）的名字树，总共 49 万对，旧代码照单全收：6.4 秒，峰值 1.29 GB，建出 49 万条 Destination 对象。

\#4612 的修法是把计数补到正确的粒度：进 `/Names` 数组之前 `entry_count += len(names) // 2`（名字成对出现），进 `/Dests` 字典之前 `entry_count += len(node)`，都是先查后做。同一棵 49 万对的树，7.3.1 在第 3 个叶子处累计到 147,004、超过 10 万就抛了，前两个叶子的 9.8 万对是它放行的全部。

## outline：读的那条路限了，写的没有

第三处最简单，PR 描述只有一句：`Previously, only the reader work would be limited.` 读 outline 的那条路（`_doc_common.py` 里的遍历）早有深度 100、条目 10 万两道限额；可写的那条路——`append`/`merge` 用的 `_get_filtered_outline`，自己把 outline 递归一遍去过滤页面——一道都没有。

演示不需要大文件：20 条 outline，把限额临时调成 5（和上游测试同一个办法）。`reader.outline` 在 7.3.0 和 7.3.1 上都抛「6 > 5」，读的那条路两版都限着。`writer.append` 在 7.3.0 上放行，把 20 条全过滤完；在 7.3.1 上抛同样的「6 > 5」。深度同理：150 层嵌套的 outline，7.3.0 放行，7.3.1 在深度 101 处抛「101 > 100」。

\#4610 给 `_get_filtered_outline` 加了 `depth` 参数和一个共享的 `_TraversalState`（计条目数），递归之前查深度、建每一条之前查条目，报错的消息格式和读的那条路一模一样。

## 同一句判据

三处补丁收进一句话：**限额要落在展开之前**。放在之后，工作已经做完、内存已经分配、列表已经切出来，那道限额形同虚设；放在之前，一次估算、一次计数就能拒绝。#4613 在切分前数结构项，#4612 在加入前数对数，#4610 在建每条前数条目，都是同一个动作换了个位置。

从 7.1.1（11-18）到 7.3.1 的三周里，pypdf 发了十项标着 Security 的修复，全部出自同一位贡献者 stefan6419846——交叉引用流、内联图像、ASCIIHexDecode、页标签、嵌入文件、/Indexed 查找表、cmap 逐行切分，直到这次的 /ToUnicode 准备阶段、named destinations 与 outline。十项都是给一条此前没有上限的路径补上限额，多数针对构造一个 PDF、让解析器分配大量内存的资源耗尽。

修前修后的对照（同一台机器、同一份夹具，峰值为进程 PeakWorkingSetSize）：

| 案例 | 7.3.0 | 7.3.1 |
| --- | --- | --- |
| `/ToUnicode` 4M 个 `]`，提取文本 | 3.31 秒 / 298 MB / 映射表 0 条 | 0.023 秒抛 `LimitReachedError` |
| `/ToUnicode` 8M 个 `]` | 6.83 秒 / 552 MB | 同抛 |
| 名字树 10 叶 × 4.9 万对 | 6.41 秒 / 1.29 GB / 49 万条 | 第 3 叶抛 `147004 > 100000` |
| outline 20 条（限额调成 5），writer.append | 放行 | 抛 `6 > 5` |
| outline 150 层嵌套（默认限额），writer.append | 放行 | 抛 `101 > 100` |

上游：`py-pdf/pypdf`，[#4613](https://github.com/py-pdf/pypdf/pull/4613)（父提交 [`d507d56`](https://github.com/py-pdf/pypdf/commit/d507d56b0062a26df68f3be2e2215cd3042d2a14)，合并提交 [`976b5f5`](https://github.com/py-pdf/pypdf/commit/976b5f51592475ad20466d121be5c820e89c607b)）、[#4612](https://github.com/py-pdf/pypdf/pull/4612)（父提交 [`0cb24f6`](https://github.com/py-pdf/pypdf/commit/0cb24f681782d3ba56e65c316b0a65dca13c44a8)，合并提交 [`d507d56`](https://github.com/py-pdf/pypdf/commit/d507d56b0062a26df68f3be2e2215cd3042d2a14)）、[#4610](https://github.com/py-pdf/pypdf/pull/4610)（父提交 [`9974121`](https://github.com/py-pdf/pypdf/commit/997412129c7d926d5151e9284f8957a54ebe388a)，合并提交 [`0cb24f6`](https://github.com/py-pdf/pypdf/commit/0cb24f681782d3ba56e65c316b0a65dca13c44a8)）。