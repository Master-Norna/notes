# 页数是对的，表是错的：pypdf 恢复缓存里写反的元组

`xref[58][2] == 0`。58 是文件里的一个偏移，0 是一个代次；这两个值在缓存里被调换了位置，页数照样是 1，测试照样绿。

这个 PR 修的是两处 xref 读取的健壮性：负偏移不再让 `seek` 崩，重建索引后停止用旧迭代器。后者成立；前者落进恢复缓存，才把这个元组翻了出来。

## 缓存与解包

[#4619](https://github.com/py-pdf/pypdf/pull/4619) 修的是一个负偏移导致的崩溃。xref 条目里写着 `-000003773`，`seek(-3773)` 抛 `ValueError: negative seek value`，打开文件就失败。PR 在 1205 行先判符号，再把它当坏条目处理：

```python
if offset < 0 and entry_type_b == b"n":
    raise ValueError(f"negative offset {offset}")
```

这个异常落到 1209 行的 `except Exception`，走恢复缓存——从文件里重新扫出每个对象的真实位置。

恢复缓存长这样（`pypdf/_reader.py:1091`）：

```python
cache[object_number] = (object_start, generation_number)
```

键是对象号，值是 `(偏移, 代次)`。既有测试 `test_load_recovery_cache`（`tests/test_reader.py:3201`）断言的正是这个顺序：`{1: (10, 0), 2: (30, 0), 3: (42, 1)}`。

缓存由 `_find_pdf_objects()` 扫出来：在字节里找 `数字 数字 obj`，同一对象号取第一个命中。这个「取第一个」是既有的恢复策略，这次不动。它服务的场景是「xref 表坏了、对象体还在」：表读不出来，就扫一遍文件，把每个对象的位置记下来。负偏移正属于这种坏表。

## 解包反了

用缓存的地方（1229 行）写成了：

```python
generation, offset = recovery_cache[num]
entry_type_b = b"n"
```

顺序反了。真实值是 `(58, 0)`，解出来 `generation=58`、`offset=0`，于是 `xref[58][2] = 0`，xref 里凭空多出一个代次 58，而代次 0 里少了对象 2。

另一个缓存 `_get_object_recovery_offset()` 没有这个问题：它的键是 `(对象号, 代次)`，值是单个偏移，没有元组解包这一步。同一个文件对象里两套缓存，一套会错、一套不会，区别就在值的形状。

这不是 #4619 写出来的。顺序在 #3887（`b5fc5aa7`）就已经反了；#4619 只是让负偏移也走进这条分支，把既有问题照了出来。

## 为什么测试没红

`reader.pages` 是懒的。它取页树时按引用里的 `(2, 0)` 去读：`xref[0][2]` 是 0，`seek(0)` 读到 `%PDF-1.7`，对象头对不上，抛 `PdfReadError: Not matching, we parse the file for it`。

`get_object()` 接住这个异常，换 `_get_object_recovery_offset(2, 0)`。那是**另一个缓存**，键是 `(对象号, 代次)`，扫一遍文件就能找回来。找到了，就把正确偏移写回 `xref[0][2]`，继续往下读。

页数 1，warning 也在，`test_read_standard_xref_table__negative_offset` 断言的两样东西都成立。错误被一次按需扫描顺手修掉了。

对用户来说，这个错在增量写回时才现形：读一遍、抽文本都正常，只有把对象按 xref 克隆到新文件时，页树才指向错对象。

## 换一个不做懒加载的消费者

新建 reader，不碰 `pages`，直接：

```python
writer = PdfWriter(reader, incremental=True)
```

增量模式假定 reader 的 xref 可信，它不做逐对象校验——这正是它适合当探针的原因。

普通 `append()` 会重建对象表，看不出 xref 的错；增量模式逐对象搬，才把「按最大代次取」这一步暴露出来。

writer 得到 0 页。增量克隆按「对象号出现在哪个代次」取最大代次（`_writer.py:1393` 起）：

```python
generation = max(
    (generation for generation, entries in reader.xref.items() if object_id in entries),
    default=0,
)
```

注释说「代次只在对象号被复用时增加，所以最大的是引用指向的版本」。在这份文件里，最大的代次是那条假记录 58。按 58 去取，取到的对象是 `/Catalog`，不是 `/Pages`。

引用本身写的是 `(2, 0)`，writer 却按 xref 里的键去找。它绕开了「按引用取」这条会自我修复的路，直接读到表里的假记录。

把两个词的位置对调，只在内存里改缓存，不动源码：

```python
return {k: (g, o) for k, (o, g) in orig(self, buf).items()}
```

同一个 reader，writer 得到 1 页，对象 2 是 `/Pages`。因果就落在这个元组上。

## 修法与验证

调用方按 `(offset, generation)` 解包。回归测试不要只断言页数：在访问 `reader.pages` 之前，先断言恢复后的 xref 条目——对象 2 在哪一代、偏移是多少。把「按需扫描会修好」这条路堵上，错误就藏不住。

按这份样本，断言可以写成：

```python
reader = PdfReader(BytesIO(data), strict=strict)
assert reader.xref[0][2] == 58      # 恢复出来的偏移，不是 0
assert 2 not in reader.xref[58]     # 没有凭空多出的代次
assert len(reader.pages) == 1
```

前两行在原测试里都没有。它们不依赖懒查询，读的就是表本身。

样本不用另造。`test_read_standard_xref_table__negative_offset` 里那份一页 fixture（`tests/test_reader.py:4244`）就是触发点：对象 2 的 xref 条目被写成 `-000003773`，负偏移分支就会跑。它的页数断言恰好走了懒查询那条自我修复的路。

## 懒查询会把错误推后

错误发生在打开时，暴露在第一次真正读对象时，而测试常常先读了 `pages`——掩盖就发生在断言之前。

这类错误有个共同形态：两个同类型的值放进一个元组，顺序只在写入与读取两处约定。类型相同，写反了不报错，只会算错。偏移与代次都是整数，正好落在这个形态里；坐标、宽高、起止位置也一样。

换一个不做懒加载的消费者当探针：增量 writer、直接 `get_object()`、把对象写出去。它们不经过那条自我修复的路径，读到的才是表里写的值。

断言的位置也要挪：放在掩盖发生之前。

一页的文件里，一个元组的位置就够让「能读」和「读对」分开。**`reader.pages` 读对了，不代表表是对的**。

对外那条评论只有三句：缓存存的是 `(offset, generation)`，这一段解包成了 `(generation, offset)`；`reader.pages` 会把错误盖住，新 reader 上的增量 writer 拿到 0 页；请对调解包顺序，并在访问 `pages` 之前断言恢复条目。

评论发在新增的负偏移分支上，PR 的 head 远端 20 项检查成功，等在维护者手里。
