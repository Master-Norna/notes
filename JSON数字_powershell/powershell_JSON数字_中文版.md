# ConvertFrom-Json 的数字：5.1 给 Decimal、7 给 Double，`0.1+0.2 -eq 0.3` 从 True 翻成 False

把同一份 `{"a": 0.1, "b": 0.2}` 交给两个 PowerShell 壳的 ConvertFrom-Json，再问 `a+b` 等不等于 0.3：Windows PowerShell 5.1 答 True，PowerShell 7 答 False。不是数据变了，是类型变了——5.1 把 `0.1` 解析成 Decimal（十进制小数），7 解析成 Double（二进制浮点）。Decimal 的 0.1+0.2 精确等于 0.3，Double 的 0.1+0.2 是 0.30000000000000004。做金额计算、数值比较的脚本从 5.1 迁到 7，行为会静默改变：不报错，只是结果对不上了。

本机实测（5.1.26100.10248 与 7.6.11），ConvertFrom-Json 给数字的类型由两件事决定：字面量怎么写、在哪个壳里。同一份 JSON 两壳解析出的类型不同，算术跟着不同。Invoke-RestMethod 拿回的 JSON 响应走的也是同一个 ConvertFrom-Json，API 脚本一样受影响。两个壳没有谁对谁错，Decimal 和 Double 各对各的用途；坑在于解析器替你选了类型、又不在输出里标出来，等你拿去做算术才发现。

## 先复现

探针 [probe-jsonint.ps1](probe-jsonint.ps1)（类型矩阵）、[probe-jsonarith.ps1](probe-jsonarith.ps1)（算术与边界）、[probe-jsonexp.ps1](probe-jsonexp.ps1)（字面量形状），两壳各跑一遍；Python 侧的对照是 [probe-jsonpy.py](probe-jsonpy.py)。最直接的对照是这两行：

```text
# 5.1
T1 a-type=Decimal sum=0.3 sum-eq-0.3=True
# 7
T1 a-type=Double sum=0.30000000000000004 sum-eq-0.3=False
```

同一份 `{"a":0.1,"b":0.2}`：5.1 里 `a` 是 Decimal，和精确是 0.3；7 里是 Double，和带尾巴，`-eq 0.3` 不成立。三个探针的跑法：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonint.ps1   -Tag 51
pwsh        -NoProfile                -File probe-jsonint.ps1   -Tag 7
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonarith.ps1 -Tag 51
pwsh        -NoProfile                -File probe-jsonarith.ps1 -Tag 7
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonexp.ps1   -Tag 51
pwsh        -NoProfile                -File probe-jsonexp.ps1   -Tag 7
python probe-jsonpy.py
```

## 类型怎么定

完整矩阵（实测，probe-jsonint 与 probe-jsonexp 跑出来）：

| 字面量 | 5.1 类型 | 7 类型 |
| --- | --- | --- |
| `100` | Int32 | Int64 |
| `1234567890123456789`（< 2^63） | Int64 | Int64 |
| `12345678901234567890`（> 2^63） | Decimal | BigInteger |
| `99999999999999999999999999999`（29 个 9，超 Decimal 范围） | Double（1E+29，精度丢） | BigInteger（精确） |
| `0.1` | Decimal | Double |
| `1e-1` | Double | Double |
| `0.10` | Decimal（保留末尾 0） | Double（1.1，末尾 0 丢） |
| `-0.0` | Decimal（符号丢，读作 0.0） | Double（保留 -0） |
| `1e400` | 报错 `Invalid JSON primitive` | Double（Infinity） |

三件事单拎出来讲。

**5.1 里字面量的写法决定类型。** `0.1` 和 `1e-1` 是同一个数，5.1 里一个是 Decimal、一个是 Double，算术完全不同。API 若一处返回 `0.1`、另一处返回 `1e-1`，5.1 脚本的行为会随字段而变——同一个接口、同一个字段名，只是序列化器换了记法，解析出来的类型就换了。7 没有这个分别，一律 Double。

**7 的 Infinity 会写坏 JSON。** `1e400` 超出 Double 范围，5.1 直接报错（宁可失败也不写脏数据），7 给 Infinity。麻烦在写回那一步：`ConvertTo-Json` 把 Infinity 写成字符串 `"Infinity"`（实测输出 `{"n":"Infinity"}`），数字成了字符串——下游严格的 JSON 解析器要么报错、要么拿到一个字符串，而这一坏是静默的，解析端不抛错。

**类型检查在两壳是反的。** `$x -is [double]` 在 5.1 为 False、7 为 True；`-is [decimal]` 反之。靠类型分支的代码两壳会走不同路，而且这种分支往往写着写着就忘了它依赖解析器的默认。

## 大整数：5.1 在 decimal 边界丢精度

小于 2^63 的整数两壳都精确（5.1 小数字给 Int32、大数字给 Int64——这个 Int32/Int64 差别有专门 issue [#14264](https://github.com/PowerShell/PowerShell/issues/14264)：解析出的数字类型变了，连字典键查找都会落空，`@{1=2}` 用 `.1` 取不到值）。超过 2^63 两壳分道：5.1 换 Decimal（28–29 位有效数字内精确），出了 Decimal 范围再落 Double——实测 29 个 9 被悄悄舍成 1E+29，后面那串 9 没了；7 换 BigInteger，任意长度都精确。所以一个 30 位的 ID，5.1 会弄坏、7 反而保得住。

对照 Python：`json.loads` 全部精确（int 任意精度），只有 `float()` 才丢（`1.2345678901234568e+18`）。大 ID 是硬需求时，用 Python 或 7 解析比 5.1 稳；实在要用 5.1，就让源头把 ID 发成字符串。

## 一个打印都看不出来的例子

金额是最容易撞上的。同一段脚本、同一份 JSON，在两个壳里跑：

```powershell
$o = '{"price": 0.1, "qty": 3}' | ConvertFrom-Json
$total = $o.price * $o.qty
$total                 # 打印
$total -eq 0.3         # 比较
```

5.1 里 `$o.price` 是 Decimal，`$total` 精确等于 0.3，`-eq 0.3` 为 True。7 里是 Double，`$total` 的真实值是 0.30000000000000004（`ToString("R")` 才看得到），`-eq 0.3` 为 False。

阴险在打印那一步：7 里 `$total` 直接打出来显示的是 `0.3`——PowerShell 的默认格式化把那条尾巴舍掉了，肉眼看不出任何异常。只有拿它去跟 0.3 比、或者求和后跟预期对，差别才显形。对账脚本里一个 `-eq`、一个 `Sum` 之后的校验，就是从 5.1 迁到 7 之后悄悄开始失败的，而日志里每一行金额都看着是对的。这也是为什么这类迁移问题难查：不是哪儿抛了异常，是同一份数据算出的数悄悄差了一条尾巴。

![同一段金额脚本在两个壳里的对照：$o.price 的类型一个 Decimal、一个 Double，$total 的真值一个精确 0.3、一个带尾巴 0.30000000000000004；打印输出两壳一模一样都是 0.3，差别只在 -eq 0.3 的比较里显形，一个 True、一个 False。](assets/fig1_hidden_tail.png)

## 谁会被咬到

三类脚本最容易撞见。一是做金额、计数、对账的：5.1 上 Decimal 把 0.1+0.2 算成精确的 0.3，迁到 7 变 Double 后就差那条尾巴，`-eq`、求和后比较、四舍五入都会显出差别，而且差得静默。二是解析 API 响应里的长 ID：订单号、用户 ID 动辄 19、20 位，5.1 超出 Decimal 范围就落 Double 丢精度，7 用 BigInteger 反而保得住——同一个接口，两壳解析出的 ID 可能不一样。三是靠类型分支的代码：`-is [double]`、`-is [decimal]` 两壳结果相反，同一段逻辑在两边走进不同分支。「调 API → ConvertFrom-Json 解析 → 计算」这条链上，5.1 和 7 的差异会一路带到最终数字。

## 怎么修与自查

修法是别再依赖解析器的默认，拿到值先 cast 成你要的类型再算：

```powershell
$o = $json | ConvertFrom-Json
$amount = [decimal]$o.price     # 金额走 decimal，精确
$count  = [int]$o.qty           # 计数走 int
$id     = [string]$o.orderId    # 大 ID 走 string，或改用 7/Python 解析
```

三个自查习惯。一，ConvertFrom-Json 之后要对字段做算术前，先看 `$x.GetType().Name` 是 Decimal、Double、Int64 还是 BigInteger，跟你预期的对不对——这一句比记住矩阵更可靠，因为矩阵随版本还会变。二，金额一律 cast 成 `[decimal]` 再算，别让 Double 决定结果——7 的 `0.1+0.2` 不等于 0.3 就是这么来的。三，JSON 里可能有 `1e400` 这类溢出值时，7 上解析完先判一下是不是 Infinity 再写回，别把 `"Infinity"` 字符串送给下游。

存量脚本要审计，搜仓库里的 ConvertFrom-Json，看解析之后有没有紧跟算术或 `-eq` 比较——有就是要复核的点。5.1 升 7 没有任何报错提醒你这一步，类型换了、算术变了，脚本照跑，只能自己扫。

5.1 的 Decimal 也有好的一面：它天然适合金额（精确、保留末尾 0）。迁到 7 时这份免费的精确没了——旧脚本在 5.1 上把金额算对，迁到 7 后得显式补 `[decimal]`，否则就退化成二进制浮点。反过来，在 7 上想要精确十进制算术，也是 cast 成 `[decimal]`，别指望解析器替你选。

## 判据

ConvertFrom-Json 没有统一的「JSON 数字类型」：5.1 对不带指数的十进制用 Decimal（算术精确、保留末尾 0，但 `-0.0` 丢符号），对带指数的、超出 Decimal 范围的整数用 Double（精度静默丢）；7 对一切十进制用 Double、对大整数用 BigInteger（精确），还把 `1e400` 变成 Infinity、能写回成 `"Infinity"` 字符串。**同一份 JSON 在两壳解析出的类型与算术结果不同**——从 5.1 迁 7 前，把数字 cast 成脚本期望的类型，别依赖解析器默认。

---

环境与复现：Windows build 26300.10251；Windows PowerShell 5.1.26100.10248、PowerShell 7.6.11；Python 3.12.14；探针脚本与本文同目录，两个壳各跑一遍。来源：PowerShell/PowerShell [#14264](https://github.com/PowerShell/PowerShell/issues/14264)（5.1 的 Int32 与 7 的 Int64 之别），github.com，2026-12-18 访问。