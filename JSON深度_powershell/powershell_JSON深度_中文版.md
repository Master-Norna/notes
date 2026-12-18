# ConvertTo-Json 的 -Depth 默认是 2：第三层起的对象变成 "@{d=1}" 字符串，5.1 连警告都没有

把对象经管道送进 JSON——API 请求、配置生成、日志导出——输出看着是 JSON，仔细一看，嵌套靠里的地方有个字符串：`"@{d=1}"` 或者 `"System.Collections.Hashtable"`。下游按对象解析的人（ConvertFrom-Json、Python、jq）拿到的是一个字符串。最容易咬人的场合是给 `Invoke-RestMethod` 拼请求体：对象整个递进去、字段名都认识，没人以为里面还藏着一层深度上限。原因是 `ConvertTo-Json` 的 `-Depth` 默认 2：第三层往下的对象**不报错、也不丢弃，而是换成一个字符串**。本机在 Windows PowerShell 5.1 与 PowerShell 7.6 下实测：5.1 完全静默，7.1 起至少给一条警告——只是警告文案说「截断」，实际行为是字符串化。

## 先复现

探针 [probe-jsondepth.ps1](probe-jsondepth.ps1) 构造一个四层嵌套对象（pscustomobject，a.b.c.d），两个壳各跑一遍。7 的默认深度输出：

```text
警告: 生成的 JSON 已截断，因为序列化已超过设置的深度 2。
{
  "a": {
    "b": {
      "c": "@{d=1}"
    }
  }
}
contains d? False
```

该在 `c` 里的 `"d": 1` 不见了，原位是一个字符串 `"@{d=1}"`——hashtable 字面量的形状，像 PowerShell 的内部表示漏进了 JSON。5.1 产出同样的内容（缩进排版不同），但没有上面那行警告。探针里那行 `contains d? False` 是最便宜的自查：在序列化结果里搜 `"d"` 这个键，默认深度下搜不到。给足深度（`-Depth 10`）就完整回来 `{"a":{"b":{"c":{"d":1}}}}`，再经 ConvertFrom-Json 往返，`back.a.b.c.d = 1`。

警告那条也有一句要留意：它每个对象只发一次（#13692 正文："The warning is only emitted once per object serialized"）——一个嵌套对象截断了好几处，也只看得到一行警告，别拿警告的条数去估截断了几处。

更隐蔽的是这份输出仍是合法 JSON：`json.loads`、jq 都不报错，只是 schema 里多出一个字符串字段；错误要等下游拿那个字段当对象往下挖才显形，而挖到的时候往往已经隔了好几层代码。

截断处的字符串形态跟着对象类型变（实测）：pscustomobject 得到 `"@{d=1}"`，hashtable 得到类型名 `"System.Collections.Hashtable"`。这两种形态正是两类对象各自字符串插值的结果（`"$psobj"` → `@{d=1}`，`"$hashtable"` → `System.Collections.Hashtable`）——截断处的替换物就是对象的字符串形式。

## 深度怎么数

数法全实测：**根对象本身不占深度；往下每层对象值占一层；标量不占深度。**

![默认 -Depth 2 下嵌套对象逐层截断：根对象不占深度，第 1、2 层对象值正常序列化，第三层对象超出深度、被换成字符串 "@{d=1}"；右侧是 -Depth 2 与 -Depth 3 起的两种输出，以及两类对象各自的截断字符串形态。](assets/fig1_depth_cutoff.png)

| 输入 | 默认深度（-Depth 2）的输出 | 说明 |
| --- | --- | --- |
| `@{a=@{b=@{c=1}}}` | 完整保留，`"c": 1` | `c=1` 是标量，不占深度 |
| pscustomobject a.b.c.d（四层对象） | `"c": "@{d=1}"` | 第三层对象超出深度 |
| 同上，`-Depth 3` | 完整保留 | 第三层刚好够 |
| `@{a=@(@{b=@{c=@{d=1}}})}` | `"b": "System.Collections.Hashtable"` | 嵌套数组也占一层，截断点提前一级 |

数组不是特例的例外：用 `-InputObject` 绑一个顶层数组，根（数组）同样不占深度，里面三层对象照样在默认深度截断；而管道形式 `$arr | ConvertTo-Json` 是另一回事——管道会把顶层数组展开，ConvertTo-Json 收到的不再是数组，输出完整、也没有警告（实测）。同一个数组，两种绑定方式两种结果。

由此估 `-Depth` 时要数对象层数，不是数字段个数：三层对象加一堆标量字段，就要 `-Depth 3`；中间夹一层数组，再多算一层。截断处的形态还顺带是个类型指纹：`@{...}` 字面量造的 hashtable 变成类型名，`[pscustomobject]`、Select-Object、ConvertFrom-Json 产出的 pscustomobject 变成 `"@{...}"` 形态——看 JSON 里那个字符串长什么样，就知道被截断的对象原来是哪类。

## 两个壳的差别

| 项 | Windows PowerShell 5.1 | PowerShell 7.6 |
| --- | --- | --- |
| 截断时警告 | 没有，完全静默 | 「生成的 JSON 已截断，因为序列化已超过设置的深度 2」（[#13692](https://github.com/PowerShell/PowerShell/pull/13692)，2020-09-28 合并、回合 7.1） |
| `-Depth 0` | 报错：最小允许 1 | 接受并警告，输出更怪的 `{"a": "@{b=}"}`（[#14830](https://github.com/PowerShell/PowerShell/pull/14830) 把下限改到 0，入 7.2） |
| `-Depth 1000` | 运行时报错 The maximum depth allowed for serialization is 100 | 参数验证拦下「参数 1000 大于允许的最大范围 100」（[#16197](https://github.com/PowerShell/PowerShell/pull/16197)，2021-10-28 合并） |

两个壳的行为差别就是那一行警告；截断的位置、字符串的形态、上下限，逐项一致。

## 默认值为什么是 2

默认值不是拍脑袋定的。#13692 的正文写着："the default `-Depth` value is 2 to avoid recursion for objects like Services on Windows"——Windows 系统对象（服务、进程）的引用图又深又绕，照原样序列化会递归爆炸，所以默认值设成 2。后来加警告时，委员会选的也是折中：改默认值会动所有存量脚本的输出，警告只提醒、不改行为。代价落在普通用户的嵌套对象上：数据悄悄没了。

警告文案还会误导：它说「截断」，行为却是字符串替换——值还留在 JSON 里，只是 schema 里多了一个字符串字段，下游按对象读就炸。

## 怎么修与自查

修是一个参数：`-Depth` 给足余量，比如 `-Depth 10`（两壳上限都是 100）。存量代码想一次摸清有多少处隐患，搜仓库里的 ConvertTo-Json 调用，没带 `-Depth` 的都是候选截断点。5.1 上没有警告可依，序列化完自查一下：

```powershell
$json = $obj | ConvertTo-Json -Depth 10
if ($json -notmatch '"d"') { throw "关键字段缺失，深度可能不够" }
```

或者往返一次验类型：ConvertFrom-Json 之后 `$back.a.b.c.d` 应该是数字，不是字符串。对象若来自 ConvertFrom-Json 或 API 响应，字段名是已知的一组，自查不如写成必留字段白名单，比盯单个键稳。7 上别把警告静音——有些脚本全局设 `$WarningPreference` 或传 `-WarningAction SilentlyContinue`，警告看不见了、截断照旧发生；这条警告是 5.1 给不了你的唯一信号。

ConvertFrom-Json 那侧没有自己的坑：单元素数组、空数组在两壳都保持数组形态（实测 `items is array? True`，空数组也不塌成 `$null`）；它也不静默截断，六层嵌套的 JSON 两壳默认都解析得完整（5.1 根本没有 -Depth 参数，7 后来才加）。坑只在序列化这侧。

## 判据

`ConvertTo-Json` 的 `-Depth` 默认 2：第三层往下的对象不报错、不丢弃，换成字符串（pscustomobject 变 `"@{...}"`，hashtable 变类型名），**5.1 连警告都没有**。给 -Depth 留足余量，5.1 上别指望工具提醒——自己验关键字段。

---

环境与复现：Windows build 26300.10251；Windows PowerShell 5.1.26100.10248、PowerShell 7.6.11；探针脚本与本文同目录，两个壳各跑一遍。来源：PowerShell/PowerShell [#13692](https://github.com/PowerShell/PowerShell/pull/13692)（截断警告，2020-09-28 合并）、[#14830](https://github.com/PowerShell/PowerShell/pull/14830)（最小深度 0，milestone 7.2.0-preview.5）、[#16197](https://github.com/PowerShell/PowerShell/pull/16197)（最大深度 100，2021-10-28 合并），github.com，2026-12-17 访问。