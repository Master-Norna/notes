# 动作字典存在间接引用里，add_action 判错了类型

pypdf 打开 PDF、改 PDF 都用它；`PageObject.add_action()` 是往页面加动作（打开时弹提示之类）的标准入口。文件里槽位（`/O`、`/C`）里的动作字典，或动作链 `/Next` 上的节点，**以间接引用存放**时——PDF 对象语法里合法的形式，多个 producer 就这么写——`add_action()` 报：

```
ParseError: The type in a page object's additional-actions key must be a DictionaryObject:
received type IndirectObject.
```

报错的是引用自身的类型，指向的东西形状完全正确。文件里长这样：

```
/AA << /O 15 0 R >>
...
15 0 obj << /Type /Action /S /JavaScript /JS (app.alert('hi');) >>
```

`/AA` 字典可以直存，咬人的是内层的 `15 0`：动作对象吊在单独的对象上，槽里只留一个引用——对象语法里和页面对象本身、`/MediaBox` 数组同一待遇。`/O`、`/C` 这些槽位是 ISO 32000-2 里页对象的附加动作（`/AA`），`_actions.py` 注释引的 §12.6.2 说的就是槽里该放的动作字典——字典按对象语法可以是间接引用，槽位上不留例外。影响 6.15.0（2026-08-06）起 6.15/6.16/6.18/6.19/6.20/6.21/7.0 全系列共 16 个发行版，7.1.0（2026-11-13）起修好，升级 `pip install -U pypdf`。只读文件不受影响，咬人的窗口是「读文件、再往页面上加动作」——改现成 PDF 的常规流程。旧版本用、又不打算加动作的，升级与否随你。

## 上一层解了，下一层没解

`_create_new()` 对 `/AA` 的走法分两层，外层细心的那行帮不了内层粗心的那行。`/AA` 字典本身有显式解析（parent 树 `_actions.py:112` 的 `page["/AA"].get_object()`），但取里面的动作值（`/O`、`/C` 槽位）走的是 `DictionaryObject.get()`——继承自 `dict`，原样返回（L140）：

```python
head = current = additional_actions.get(trigger_name)
if not isinstance(head, DictionaryObject):
    raise ParseError(
        f"The type in a page object's additional-actions key must be a DictionaryObject: "
        f"received type {type(head).__name__}."
    )
```

不对称的根在类定义里（`_data_structures.py:562`）：`page["/AA"]` 这种**下标**取完自动 `get_object()`，`get()` 不。同一个类，外层走了两道保险（L112 显式解析 + L127 下标再解析一次），内层一道没有。动作字典在文件里和页面对象、`/MediaBox` 数组没有本质差别——都能是间接引用，这个形状 PR 作者也明说：不是手搓文件才有的，多个 producer 就这么写。

![指针都落在对的字典上：L112/L127 跟了指针，L140/L150 的 get() 拿到引用本身，链尾 null 被克隆游走的下标带进循环、下一轮 L445 裸读炸掉——修复给每处裸取补上 get_object()，报错从此报指向物的类型](assets/indirect-access.png)

## 谎言的两种面孔

同一个裸取，两个入口。触发槽本身是间接引用，上面那个 `isinstance` 不成立，ParseError。动作链的 `/Next` 节点是间接引用（L150 的 `current.get("/Next", None)`），`IndirectObject` 既不是 `ArrayObject` 也不是 `DictionaryObject` 的子类，L156 是 TypeError：

```
TypeError: An action dictionary's Next entry must be an Action dictionary or an array of
Action dictionaries: received type IndirectObject.
```

`/Next` 是数组时，末端元素（L168）也裸取。三处形状，指向物全是对的动作字典，错误消息一律报引用自己的类型——第一眼看到消息的人多半会以为"引用不就是合法形状吗"。两个错还能判形：ParseError 是触发槽本身挂的引用；TypeError 要槽位先直存、链上走到引用节点才轮到——哪个错炸了，引用就挂在哪一层。

四个半月里它没在 main 的测试套件里出现过：整个文件 13 个测试函数没有一个构造间接动作（`_add_object` 与 `IndirectObject` 出现 0 次），纯内存构造出来的全是直存字典，裸取假设出厂即成立。

## 门后的第二道裂缝

第一道修完，append 能顺着链走到底，一碰 `PdfWriter.add_page()`，克隆路径 `DictionaryObject._clone()` 的 `/Next` 链游走自己先炸。这个游走的进入条件很宽：字典克隆时，只要某个键的值是间接引用、解出来是字典、`/Type` 相容，就顺着整条链逐节点克隆到目标文档。然后它做了两个假设。

其一，`cur_obj.indirect_reference` 可以裸读（L445）——这东西只是类上的一个裸注解（`_base.py:60`，没有赋值），实例上没有就是没有。add_action 追加的新动作是内存里直建的字典，没有引用，游走到它：`AttributeError`。L462 的 `clon.indirect_reference` 同理：源没有引用时 `_reference_clone` 原样返回 direct clone，写回链之前先炸。

其二，游走有界。取下一节点是下标（L468），自动解引用；链尾是 `NullObject`，不是 `None`，循环继续，下一轮 L445 再炸。这个形状**不需要经过 add_action**：`/Next` 链以 null 收尾的文件，单是 `add_page()` 就报 `'NullObject' object has no attribute 'indirect_reference'`，6.x 带着。而其一的形状在 6.x 里**不可达**——add_action 自己先炸，用户走不到 add_page 那一步：第二道裂缝的这条脸，藏在第一道裂缝后面，修完第一道才露脸。

## 修的是读，文档结构不动

`_actions.py` +6/−6：触发值、`/Next`、数组末端三处各补一次 `get_object()`，形状检查改在解析后做，错误消息从此报**指向物的实际类型**。真坏值（比如 `NameObject`）解析后还是自己，报错一字不差。类定义里「下标自动解、`get()` 不解」的不对称原样保留——修的是调用侧漏掉的那几次 `get_object()`，不是类。

伏笔在 `head`：解出来的字典不写回 `/AA`，原间接引用保留——写回去就是 inline。修的是读，文档结构不动。

克隆路径 +8/−3：`getattr` 防御读；clone 有引用挂引用、没有就直存 clone 本体；下一节点不是字典就停，`NullObject` 不再入循环。

## 为什么藏了四个半月

actions 模块 2026-06-24 出厂（#3552）。6.14 线发完（06-23，`_actions.py` 尚不存在）的第二天合并，下一版 6.15.0 等到 08-06 才截，此后 16 个版本全带，逐个 tag 核过文件内容。`_actions.py` 的全部历史只有三笔：出厂、09-15 把 `add_js` 迁进来、本次修复。测试套件不构造间接动作、错误消息的 `received type` 没人核过说的是指向物还是引用自身，两个盲区各欠一段。

评审从 11-09 的 CHANGES_REQUESTED 到 11-11 的批准，两轮实质讨论：head/current 分置（合并赋值的写法会把引用内联成直存，回归断言就是"append 之后仍是 `IndirectObject`"），克隆游走的「有引用/无引用」双形状；中间一轮返工把解析简化、多余的类型声明删掉、把克隆的终止条件写成显式判断。修复已在 7.1.0、7.1.1、7.2.0。

## 复现

工程在 `间接动作_pypdf/action_indirect_demo/`，`python -B run.py --test` 约 5 秒：四个用例各在修复前后快照的子进程里跑（Windows，Python 3.12.14），两棵快照（父提交 / 合并提交）只取 `pypdf/` 包各 60 个文件，子进程启动时断言 `pypdf.__file__` 落在 vendor 里——本机装没装 pypdf 不影响结论。文件里那种间接形状不用手搓字节：库自己的 `writer._add_object()` 配合一次写盘重读就构造出来，和 demo 里的 `/O 15 0 R` 同形。`--json` 把八格结果一次落盘，表里修前那列的错误消息是逐字输出。

| 用例 | 形状 | 修前实测（父提交） | 修后实测（合并提交） |
| --- | --- | --- | --- |
| 触发槽间接 | `/O` 是引用 | ParseError（报 IndirectObject） | 过，`/O` 仍是引用 |
| `/Next` 间接节点 | 链中有引用 | TypeError（同上） | 过，三节点链过 `add_page` 全程存留 |
| 链尾 null | 引用 + null 尾，不经 add_action | AttributeError（NullObject 无 indirect_reference） | 过，重读仍是 null |
| 裸值 NameObject | `/O` 直存 `/xyzzy` | ParseError（报 NameObject） | 同左，一字不差 |

上游新增的两个测试（纯 BytesIO 构造、不依赖样本文件）在修复快照上单独跑过，都过。

上游：`py-pdf/pypdf`，[#4373](https://github.com/py-pdf/pypdf/pull/4373)，父提交 [6d4a358d](https://github.com/py-pdf/pypdf/commit/6d4a358dacececb9cfdf7bd67d0cad29a1ee4ca0)，合并提交 [757b0fba](https://github.com/py-pdf/pypdf/commit/757b0fba5d008d8bd568b3b155e85894a272c544).
