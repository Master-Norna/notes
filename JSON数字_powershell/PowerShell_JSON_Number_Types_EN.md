# ConvertFrom-Json numbers: 5.1 gives Decimal, 7 gives Double, and `0.1+0.2 -eq 0.3` flips from True to False

Feed the same `{"a": 0.1, "b": 0.2}` to ConvertFrom-Json in the two PowerShell shells, then ask whether `a+b` equals 0.3: Windows PowerShell 5.1 answers True, PowerShell 7 answers False. The data did not change — the types did. 5.1 parses `0.1` as Decimal (a decimal fraction); 7 parses it as Double (binary floating point). Decimal's 0.1+0.2 is exactly 0.3; Double's 0.1+0.2 is 0.30000000000000004. Scripts doing money math or numeric comparisons change behavior silently when they move from 5.1 to 7: no error, the results just stop matching.

Measured here (5.1.26100.10248 and 7.6.11): the type ConvertFrom-Json gives a number is decided by two things — how the literal is written, and which shell it runs in. The same JSON parses to different types in the two shells, and the arithmetic follows. Invoke-RestMethod responses go through the same ConvertFrom-Json, so API scripts are affected the same way. Neither shell is wrong; Decimal and Double each suit their purpose. The trap is that the parser picks the type for you and does not mark it in the output — you find out when you do arithmetic with it.

## Reproduce it first

The probes are [probe-jsonint.ps1](probe-jsonint.ps1) (the type matrix), [probe-jsonarith.ps1](probe-jsonarith.ps1) (arithmetic and edge cases), [probe-jsonexp.ps1](probe-jsonexp.ps1) (literal shapes), each run once under both shells; the Python-side comparison is [probe-jsonpy.py](probe-jsonpy.py). The most direct contrast is these two lines:

```text
# 5.1
T1 a-type=Decimal sum=0.3 sum-eq-0.3=True
# 7
T1 a-type=Double sum=0.30000000000000004 sum-eq-0.3=False
```

Same `{"a":0.1,"b":0.2}`: in 5.1, `a` is Decimal and the sum is exactly 0.3; in 7 it is Double, the sum carries a tail, and `-eq 0.3` fails. How to run the three probes:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonint.ps1   -Tag 51
pwsh        -NoProfile                -File probe-jsonint.ps1   -Tag 7
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonarith.ps1 -Tag 51
pwsh        -NoProfile                -File probe-jsonarith.ps1 -Tag 7
powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsonexp.ps1   -Tag 51
pwsh        -NoProfile                -File probe-jsonexp.ps1   -Tag 7
python probe-jsonpy.py
```

## How the type is decided

The full matrix (measured, from probe-jsonint and probe-jsonexp):

| Literal | 5.1 type | 7 type |
| --- | --- | --- |
| `100` | Int32 | Int64 |
| `1234567890123456789` (< 2^63) | Int64 | Int64 |
| `12345678901234567890` (> 2^63) | Decimal | BigInteger |
| `99999999999999999999999999999` (29 nines, beyond Decimal range) | Double (1E+29, precision lost) | BigInteger (exact) |
| `0.1` | Decimal | Double |
| `1e-1` | Double | Double |
| `0.10` | Decimal (trailing zero kept) | Double (1.1, trailing zero lost) |
| `-0.0` | Decimal (sign lost, reads as 0.0) | Double (-0 kept) |
| `1e400` | error `Invalid JSON primitive` | Double (Infinity) |

Three things deserve to be pulled out.

**In 5.1 the literal's shape decides the type.** `0.1` and `1e-1` are the same number, yet in 5.1 one is Decimal and the other Double, with completely different arithmetic. If an API returns `0.1` in one place and `1e-1` in another, a 5.1 script's behavior varies field by field — same endpoint, same field name, only the serializer's notation changed, and the parsed type changed. 7 makes no such distinction: always Double.

**7's Infinity corrupts JSON on the way back out.** `1e400` exceeds Double's range; 5.1 fails outright (it would rather error than write dirty data), 7 yields Infinity. The trouble is on the write-back step: `ConvertTo-Json` renders Infinity as the string `"Infinity"` (measured output `{"n":"Infinity"}`) — a number becomes a string, and downstream strict JSON parsers either error out or receive a string, silently: the parsing end raises nothing.

**Type checks run backwards between the shells.** `$x -is [double]` is False in 5.1 and True in 7; `-is [decimal]` is the other way around. Code that branches on type walks different paths in the two shells, and such branches tend to forget, over time, that they depend on the parser's defaults.

## Big integers: 5.1 loses precision at the decimal boundary

Below 2^63 both shells are exact (5.1 gives small numbers Int32 and large ones Int64 — that Int32/Int64 split has its own issue [#14264](https://github.com/PowerShell/PowerShell/issues/14264): the parsed number type changes, and even dictionary key lookups miss, `@{1=2}` not retrievable with `.1`). Above 2^63 the two shells part ways: 5.1 switches to Decimal (exact within 28–29 significant digits), and beyond Decimal's range it falls back to Double — measured, 29 nines are quietly rounded to 1E+29, the trailing nines gone; 7 switches to BigInteger, exact at any length. So a 30-digit ID: 5.1 corrupts it, 7 actually preserves it.

Compared with Python: `json.loads` is exact throughout (int has arbitrary precision); only `float()` loses (`1.2345678901234568e+18`). When big IDs are a hard requirement, parsing with Python or 7 is steadier than 5.1; if you must use 5.1, have the source send IDs as strings.

## An example even printing cannot reveal

Money is where you hit it most easily. The same script, the same JSON, run in the two shells:

```powershell
$o = '{"price": 0.1, "qty": 3}' | ConvertFrom-Json
$total = $o.price * $o.qty
$total                 # print
$total -eq 0.3         # compare
```

In 5.1, `$o.price` is Decimal, `$total` equals 0.3 exactly, and `-eq 0.3` is True. In 7 it is Double: the true value of `$total` is 0.30000000000000004 (visible only with `ToString("R")`), and `-eq 0.3` is False.

The insidious part is the print step: in 7, `$total` printed as-is shows `0.3` — PowerShell's default formatting rounds that tail away, and nothing looks wrong to the eye. Only when you compare it against 0.3, or check it against an expectation after a Sum, does the difference show. In a reconciliation script, one `-eq`, one post-Sum check: these start failing silently after the move from 5.1 to 7, while every amount line in the log still looks correct. That is also why this class of migration problem is hard to chase: nothing throws; the same data computes a number that is quietly off by one tail.

![The same money script in the two shells side by side: $o.price is Decimal in one and Double in the other; $total's true value is exactly 0.3 in one and carries the tail 0.30000000000000004 in the other. The printed output is identical in both shells — 0.3 — and the difference shows only in the -eq 0.3 comparison: one True, one False.](assets/fig1_hidden_tail.png)

## Who gets bitten

Three kinds of scripts meet it most easily. First, money, counts, reconciliation: on 5.1, Decimal computes 0.1+0.2 as exactly 0.3; after the move to 7 with Double, that tail appears, and `-eq`, post-Sum comparisons, and rounding all show the difference — silently. Second, long IDs in API responses: order numbers and user IDs run to 19 or 20 digits; 5.1 beyond Decimal's range falls to Double and loses precision, while 7's BigInteger actually preserves them — same endpoint, possibly different parsed IDs in the two shells. Third, code that branches on type: `-is [double]` and `-is [decimal]` give opposite results in the two shells, so the same logic walks different branches. On the chain "call the API → parse with ConvertFrom-Json → compute", the 5.1-vs-7 difference travels all the way to the final number.

## How to fix it and how to check

The fix is to stop relying on the parser's defaults: cast each value to the type you want before computing.

```powershell
$o = $json | ConvertFrom-Json
$amount = [decimal]$o.price     # money goes through decimal, exact
$count  = [int]$o.qty           # counts go through int
$id     = [string]$o.orderId    # big IDs go through string, or parse with 7/Python
```

Three self-check habits. One: after ConvertFrom-Json and before doing arithmetic on a field, look at `$x.GetType().Name` — Decimal, Double, Int64, or BigInteger — and check it against what you expect; this one line is more reliable than memorizing the matrix, because the matrix changes with versions. Two: cast money to `[decimal]` before computing; do not let Double decide the result — that is exactly where 7's `0.1+0.2 ≠ 0.3` comes from. Three: when the JSON may carry overflow values like `1e400`, on 7 check for Infinity after parsing and before writing back; do not send the `"Infinity"` string downstream.

Existing scripts need an audit: search the repository for ConvertFrom-Json and look at whether arithmetic or `-eq` comparisons follow the parse — where they do is where you re-check. The 5.1-to-7 upgrade gives no warning about this step at all: the type changed, the arithmetic changed, the script still runs; you have to scan for it yourself.

5.1's Decimal has a bright side too: it suits money naturally (exact, trailing zeros kept). That free exactness is gone on the move to 7 — old scripts that computed money correctly on 5.1 need explicit `[decimal]` after the move, or they degrade to binary floating point. Conversely, when you want exact decimal arithmetic on 7, cast to `[decimal]`; do not expect the parser to choose for you.

## The rule

ConvertFrom-Json has no single "JSON number type": 5.1 uses Decimal for decimal literals without exponents (exact arithmetic, trailing zeros kept, but `-0.0` loses its sign), and Double for exponent-form and beyond-Decimal-range integers (precision silently lost); 7 uses Double for all decimals and BigInteger for big integers (exact), turns `1e400` into Infinity, and can write it back as the `"Infinity"` string. **The same JSON parses to different types and different arithmetic results in the two shells** — before migrating from 5.1 to 7, cast numbers to the type your script expects; do not rely on the parser's defaults.

---

Environment and reproduction: Windows build 26300.10251; Windows PowerShell 5.1.26100.10248, PowerShell 7.6.11; Python 3.12.14; the probe scripts sit next to this article and were run once under each shell. Sources: PowerShell/PowerShell [#14264](https://github.com/PowerShell/PowerShell/issues/14264) (the Int32-vs-Int64 split between 5.1 and 7), github.com, accessed 2026-12-18.
