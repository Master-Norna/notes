# action indirect demo

对比 pypdf 的 `PageObject.add_action()` 在动作字典以间接引用存放时
（PR [#4373](https://github.com/py-pdf/pypdf/pull/4373)）修复前后的行为。

- `vendor/pypdf-parent/` 是父提交 `6d4a358d` 的 `pypdf/` 包（60 文件），
  `vendor/pypdf-merged/` 是合并提交 `757b0fba` 的同款；逐文件 SHA-256
  与文件数记在 `provenance.json`。
- 四个用例各在隔离子进程里跑，启动时断言 `pypdf.__file__` 落在 vendor 内，
  本机装没装 pypdf 不影响结论。
- 文件里那种间接形状不手搓字节：`writer._add_object()` 加一次写盘重读构造。

## 跑法

```sh
python -B run.py --test    # 4 用例 × 2 快照，约 5 秒
python -B run.py --json    # 八格结果一次落盘
```

四用例：触发槽间接（ParseError → 过、引用保留）、`/Next` 间接节点
（TypeError → 三节点链过 `add_page`）、链尾 null（不经 add_action，
`add_page()` 即 AttributeError → 过、重读仍是 null）、裸值 NameObject
（错误契约一字不差）。

取证记录在 `.yan/pypdf-indirect-action/`；`LICENSE` 为上游（逐字）。
