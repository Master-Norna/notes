# 共用一份 /Resources 的 Form XObject：pypdf 的 page.images 列了 201 条路径

一个页面资源里挂 200 个 Form XObject，共用同一份间接 `/Resources` 字典，字典里只有一张图。问 `page.images.keys()`：base `16acf041` 返回 201 项，从 `/Im0`、`['/Fm0', '/Im0']` 一路排到 200 层的前缀；[#4763](https://github.com/py-pdf/pypdf/pull/4763) 的 head `bf1b677c` 只返回 `['/Im0']`。把 200 个平铺的表单换成 1,200 层嵌套的 Form，base 会把递归撞破，最外层看到 `PdfReadError`（里层是 `RecursionError`）；head 在 0.04 秒里给出 1 个键。issue #4762 是同一天由 iammayankg 报告的，PR 就由他带着 `Closes #4762` 开了出来。

`page.images.keys()` 返回的键是 `page.images[key]` 回查一张图用的：顶层图是 `'/Im0'`，嵌在 Form 里的图是一串名字 `['/Fm0', '/Im0']`，`_get_image()` 按这串名字逐段往下找。重复的前缀路径意味着同一个图像对象在 `for image in page.images` 里会被数很多遍。

## 共享的 /Resources 不是树

Form XObject 是 PDF 里可以反复 `Do` 的一段内容流，它带着自己的 `/Resources` 字典，字典的 `/XObject` 里可以再列图像和别的 Form。同一个 `/Resources` 对象被多个 Form 引用，PDF 本身允许，也节省空间。

`_get_ids_image()` 沿资源字典找图，遇到 Form 就把 `[*ancest, o]` 传给下一层递归（base `pypdf/_page.py:781`）。顶层图记成字符串 `/Im0`，嵌套图记成名字列表；每进一个 Form，就把它的名字接到 `ancest` 尾部。一条正常的 Form 链每层只被走到一次，每张图对应一条路径。共享之后，同一个 `/Resources` 字典下有 200 个 `/Fm0`…`/Fm199`，每个的 `/Resources` 又指回这份字典，base 给出的列表就成了 `/Im0`、`['/Fm0', '/Im0']`、`['/Fm0', '/Fm1', '/Im0']`……共 201 条。

base 的 `call_stack` 按 `indirect_reference` 早退，可共享 `/Resources` 的 200 个 Form 各有各的引用，名字一路换下去，每一层对 `call_stack` 来说都是新的。另一种共享形态是 `/Resources` 各是各的字典、里面的 `/XObject` 项指向同一个间接字典；base 同样会把这份字典翻来覆去地扫，head 的 `seen_xobjects` 用 `("x", raw_x_object)` 或 `("r", raw_resources)` 键把它认出来。

同一份合成的页面在 issue #4762 里量过：n=50、100、200 时 base 的 `page.images.keys()` 约 15、112、958 毫秒，返回 51、101、201 个键。本次探针在本机复量是 0.01、0.06、0.47 秒，键数 51、101、201；head 三档都是 1 个键（`['/Im0']`）、0.00 秒。增长随 n 立方的样子，和 `_i in call_stack` 的线性查找、每层还要扫完整份字典对得上。

![200 个 Form XObject 共用一份 /Resources：base 的 keys() 是 201 条前缀路径（/Im0、['/Fm0','/Im0']、['/Fm0','/Fm1','/Im0'] …），n=200 时 0.47 秒；head 只给 ['/Im0']，0.00 秒。1,200 层深链 base 抛 PdfReadError（里层 RecursionError），head 0.04 秒返回 1 个键](assets/fig1_shared_resources.png)

## 深链、迭代与直接对象

`_get_ids_image()` 与 `_get_image()` 原本都是每嵌套一层递归一次。1,200 层的 Form 链在 base 上走 0.11 秒后抛 `PdfReadError`，异常里裹着 `RecursionError`；head 改成迭代（`stack` 显式入栈，子节点反序 push 以保持字典顺序），0.04 秒返回 1 个键，这个键是那条 1,200 个名字的路径。

`images[key]` 取图走 `_get_image()`，base 每下一层就递归自己。同样的结构在取值时也会撞递归上限；head 把它改成 `while True` 循环，用 `path` 与 `pos` 逐段下钻，遇到 `/Image` 才构造 `ImageFile`。探针把路径缺失、路径里不是图、空路径那几种报错的文案逐条比对过，两棵树相同。

base 还会把直接写在页面或 Form 字典里的 Form XObject 漏掉：直接对象的 `indirect_reference` 是 `None`，和根那一层压进 `call_stack` 的 `None` 撞上，一进递归就返回空列表。head 的 `seen_objects` 对没有引用的对象改用 `id()`，一条 `test_images__direct_form_xobject` 锁住这一格：base 给 `[]`，head 给 `[["/Fm0", "/Im0"]]`。

还有一种边界：`/XObject` 字典里混进一个不是字典的值（比如一个数字）时，两边都会打一条 `XObject resources are not a dictionary` 的 warning、照样列出兄弟图像 `/Im0`；这条测试给新实现当护栏。循环引用的两个 Form（`/Fm0` 指 `/Fm1`、`/Fm1` 指回 `/Fm0`）也能停下来，`seen_objects` 把它挡在第二圈之前，head 上也是这样。

## head 做了什么

head 的 `_get_ids_image()` 用迭代的 DFS 前序遍历：`stack` 里放 `(字典, 路径, is_child_entry)`，用 `seen_objects`（`indirect_reference`，没有则 `id()`）跳过已访问对象；`seen_xobjects` 按 `/XObject` 字典的身份去重，键取 `("x", raw_x_object)`、`("r", raw_resources)` 或 `("id", id(x_object))`。`is_child_entry` 标出的是「从某一层字典里取到的子项」：只有子项才按 `/Subtype` 判图像并记路径，根页字典不走这一支。走到 Image 节点就记一条路径。`_get_image()` 也改成 `while` 循环，顺着路径下钻。

两套 `seen` 各管一件事：`seen_objects` 拦住同一个 Form 被反复下钻，`seen_xobjects` 拦住同一份 `/XObject` 字典被多个父节点反复扫描。字典是间接对象时按引用记键，是直接的 `DictionaryObject` 时按 `id()`，所以两种写法都能去重。子节点是倒序 `extend` 进 `stack` 的，弹出来就还是字典顺序；`images.keys()` 的先后因此与 base 的枚举顺序一致。可迁移的判据是：共享资源构成的是图，不能当树来递归；按对象身份去重，深度交给显式栈。

`seen_xobjects` 是全局的，于是同一个 `/Resources` 的别名会合并。两个 Form 共用一份 `/Resources` 时，base 列出 `[["/Fm0", "/Im0"], ["/Fm1", "/Im0"]]`，head 只列前者；图像还在，沿 `/Fm0` 那条路径一样取得到。这是 head 有意去重的那一档，#4762 的「expected ids == ["/Im0"]」也朝这个方向。

## 语料与测试

用 `PdfReader` 逐份打开 PDFBOX 语料里 5 MB 以下的 3,703 份（语料共 3,791 份），对每页调 `page.images.keys()`，base 与 head 各记一份 JSONL；每份文件给 20 秒超时，两边都没有超时记录，也没有 error 行。两边都是 3,703 行，逐行比出来 9 份不同，其中 2 份只是 `LimitReachedError` 文案里的对象地址不同；把地址归一化后剩 7 份真实差异。7 份全是 base 多出的前缀路径被收敛：`PDFBOX-4157-0.pdf` 的一页从 5 条变 1 条 `['/Im4']`，`PDFBOX-4955-1` 到 `-4` 同形，`PDFBOX-4172-2` 与 `-3` 的每页从一长串前缀路径变成 4 个平铺键。按对象号算的唯一图像集合不变。

仓库 `resources` 下 76 份可读 PDF 的键名与逐图 sha256 两份记录完全相同（`get_base_*.json` 与 `get_head_*.json` 的文件哈希一致）。issue 里那份真实的 arXiv 论文 `2508.13113v2.pdf` 第 2 页有 2,296 个 `/Form` 共享一个 `/Resources` 对象：issue 报告里 `list(page.images)` 超过 10 秒没跑完；本次复量是 base 用 20 秒后 `RecursionError`，head 0.25 秒返回 10 个键。

| 合成场景 | base `16acf041` | head `bf1b677c` |
| --- | --- | --- |
| 200 个 Form 共享 `/Resources` | 201 键，0.47 秒 | 1 键 `['/Im0']`，0.00 秒 |
| 1,200 层深链 | `PdfReadError`（`RecursionError`），0.11 秒 | 1 键，0.04 秒 |
| 直接 Form XObject | `[]` | `[["/Fm0", "/Im0"]]` |

新测试在 `tests/test_images.py` 加了 7 条：共享 `/Resources` 的 200 个 Form、共享 `/XObject` 字典的 100 个 Form、1,200 层深链、直接（非间接）Form、坏 `/XObject` 留着兄弟图、循环 Form、带显式 ancest/call_stack 的调用。其中共享资源、共享 `/XObject` 字典、深链和循环 Form 四条带 `@pytest.mark.timeout(5)`。最后一条守着旧调用方式：直接调 `_get_ids_image(form_obj, ancest=["/Fm0"], call_stack=[])`，仍按传入的 `ancest` 返回 `[["/Fm0", "/Im0"]]`，签名没改，传进来的 `call_stack` 被收进 `seen_objects`。head 上 7 条全过；跳过联网用例后的 `tests/test_images.py` 是 64 passed，13 条 failed 全是要 `sample-files` 里缺失样本的环境失败。整个 PR 是 2 个文件、+298/−89（`pypdf/_page.py` 占 205 行，`tests/test_images.py` 占 182 行）。

## 怎么复现

探针 `共享XObject_pypdf/probe_4763_shared.py` 只用 `PdfWriter` 造的合成 PDF，不依赖外部样本：一页 72×72，一张 1×1 的灰度图，200 个 Form 的 `/Resources` 都指向同一个 `IndirectObject`；深链那段则一层层套 1,200 个 Form。本机是 Windows、Python 3.12.14。在 Note 仓库根目录：

```powershell
$base = 'D:\Open-sourse\pypdf\wt\r14-base'
$head = 'D:\Open-sourse\pypdf\wt\r14-4763'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $base
python -B 共享XObject_pypdf\probe_4763_shared.py
$env:PYTHONPATH = $head
python -B 共享XObject_pypdf\probe_4763_shared.py
```

base 的输出是 `shared_resources: n=50/100/200 keys=51/101/201`（0.01/0.06/0.47 秒）与 `deep_chain: n=1200 PdfReadError after 0.11s`；head 是三档 `keys=1 ['/Im0'] 0.00s` 与 `deep_chain: n=1200 keys=1 0.04s`。

上游：`py-pdf/pypdf`，[#4763](https://github.com/py-pdf/pypdf/pull/4763)，[#4762](https://github.com/py-pdf/pypdf/issues/4762)，父提交 [`16acf041`](https://github.com/py-pdf/pypdf/commit/16acf04186303da0e30f84a76fb9329a33b83d48)，当前 head [`bf1b677c`](https://github.com/py-pdf/pypdf/commit/bf1b677c54168401f36fdcb05bfd5afbdc585e12)；PR open，尚无合并提交。
