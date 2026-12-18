# ConvertTo-Json's -Depth defaults to 2: objects from the third level down become "@{d=1}" strings, and 5.1 does not even warn

Pipe an object into JSON — an API request, generated config, an exported log — and the output looks like JSON; look closer and there is a string sitting where the nesting runs deep: `"@{d=1}"` or `"System.Collections.Hashtable"`. Whoever downstream parses that field as an object (ConvertFrom-Json, Python, jq) gets a string. The most biting case is building a request body for `Invoke-RestMethod`: the object goes in whole, every field name is recognized, and nobody suspects a depth limit is hiding inside. The reason is that `ConvertTo-Json`'s `-Depth` defaults to 2: objects from the third level down are **not an error, not dropped — they are replaced by a string**. Measured here on Windows PowerShell 5.1 and PowerShell 7.6: 5.1 is completely silent; from 7.1 there is at least one warning — except the warning says "truncated" while the actual behavior is string replacement.

## Reproduce it first

The probe [probe-jsondepth.ps1](probe-jsondepth.ps1) builds one four-level nested object (pscustomobject, a.b.c.d) and runs it under each shell. The 7 output at the default depth (on this machine the warning prints in Chinese; here is the English text of the same message):

```text
WARNING: Resulting JSON is truncated as serialization has exceeded the set depth of 2.
{
  "a": {
    "b": {
      "c": "@{d=1}"
    }
  }
}
contains d? False
```

The `"d": 1` that belonged inside `c` is gone; in its place sits the string `"@{d=1}"` — the shape of a hashtable literal, as if PowerShell's internal representation leaked into the JSON. 5.1 produces the same content (only the indentation differs) but no warning line at all. The probe's `contains d? False` line is the cheapest self-check: search the serialized result for the key `"d"` — at the default depth it is not there. Give enough depth (`-Depth 10`) and the full `{"a":{"b":{"c":{"d":1}}}}` comes back; after a round trip through ConvertFrom-Json, `back.a.b.c.d = 1`.

One caveat about the warning: it is emitted only once per object (#13692: "The warning is only emitted once per object serialized") — a nested object truncated in several places still yields a single warning line, so do not count warning lines to estimate how many places were cut.

More insidiously, the output is still valid JSON: `json.loads` and jq raise no error — the schema simply carries one extra string field. The failure surfaces only when something downstream reads that field as an object and digs deeper, and by then the breakage is often several layers of code away.

The shape of the replacement string follows the object type (measured): a pscustomobject yields `"@{d=1}"`, a hashtable yields the type name `"System.Collections.Hashtable"`. These are exactly what each type's string interpolation produces (`"$psobj"` → `@{d=1}`, `"$hashtable"` → `System.Collections.Hashtable`) — the replacement at the cutoff is the object's string form.

## How the depth is counted

The counting is all measured: **the root object itself takes no depth; every object value one level down takes one; scalars take none.**

![Under the default -Depth 2, nested objects are cut off level by level: the root object takes no depth, the first- and second-level object values serialize normally, the third-level object exceeds the depth and is replaced by the string "@{d=1}"; on the right are the two outputs at -Depth 2 and from -Depth 3 up, plus the cutoff string shapes of the two object types.](assets/fig1_depth_cutoff.png)

| Input | Output at default depth (-Depth 2) | Note |
| --- | --- | --- |
| `@{a=@{b=@{c=1}}}` | kept in full, `"c": 1` | `c=1` is a scalar; scalars take no depth |
| pscustomobject a.b.c.d (four object levels) | `"c": "@{d=1}"` | the third-level object exceeds the depth |
| same, `-Depth 3` | kept in full | three levels just fit |
| `@{a=@(@{b=@{c=@{d=1}}})}` | `"b": "System.Collections.Hashtable"` | a nested array also takes one level; the cutoff moves up one |

Arrays are no exception: bind a top-level array with `-InputObject` and the root (the array) takes no depth either — the three object levels inside still cut off at the default depth. The pipeline form `$arr | ConvertTo-Json` is a different story: the pipeline expands the top-level array, ConvertTo-Json no longer receives an array, and the output is complete with no warning (measured). The same array, two ways of binding, two results.

So when sizing `-Depth`, count object levels, not fields: three object levels plus a pile of scalar fields need `-Depth 3`; an array level in the middle adds one more. The cutoff shape doubles as a type fingerprint: a hashtable built from an `@{...}` literal becomes the type name, while a pscustomobject from `[pscustomobject]`, Select-Object, or ConvertFrom-Json becomes the `"@{...}"` shape — glance at the string in the JSON and you can tell which type was truncated.

## What differs between the two shells

| Item | Windows PowerShell 5.1 | PowerShell 7.6 |
| --- | --- | --- |
| Warning on cutoff | none, completely silent | "Resulting JSON is truncated as serialization has exceeded the set depth of 2" ([#13692](https://github.com/PowerShell/PowerShell/pull/13692), merged 2020-09-28, backported to 7.1) |
| `-Depth 0` | error: the 0 argument is less than the minimum allowed range of 1 | accepts with a warning and emits the weirder `{"a": "@{b=}"}` ([#14830](https://github.com/PowerShell/PowerShell/pull/14830) lowered the floor to 0, in 7.2) |
| `-Depth 1000` | runtime error: The maximum depth allowed for serialization is 100 | parameter validation rejects it: the 1000 argument is greater than the maximum allowed range of 100 ([#16197](https://github.com/PowerShell/PowerShell/pull/16197), merged 2021-10-28) |

The behavioral difference between the two shells is that one warning line; the cutoff position, the string shapes, and the upper and lower bounds agree item by item.

## Why the default is 2

The default was not chosen on a whim. The body of #13692 says: "the default `-Depth` value is 2 to avoid recursion for objects like Services on Windows" — the reference graphs of Windows system objects (services, processes) are deep and tangled, and serializing them as-is would blow up recursion, so the default was set to 2. When the warning was added later, the committee chose the middle path too: changing the default would alter the output of every existing script, so the warning only informs and does not change behavior. The cost lands on ordinary users' nested objects: the data quietly disappears.

The warning message also misleads: it says "truncated", but the behavior is string replacement — the value stays in the JSON, the schema simply gains a string field, and anything downstream reading it as an object breaks.

## How to fix it and how to check

The fix is one parameter: give `-Depth` enough headroom, say `-Depth 10` (both shells cap at 100). To audit existing code in one pass, search the repository for ConvertTo-Json calls; every one without `-Depth` is a candidate cutoff point. On 5.1 there is no warning to rely on, so self-check after serializing:

```powershell
$json = $obj | ConvertTo-Json -Depth 10
if ($json -notmatch '"d"') { throw "key field missing; depth may be too low" }
```

Or round-trip once to verify the type: after ConvertFrom-Json, `$back.a.b.c.d` should be a number, not a string. If the object comes from ConvertFrom-Json or an API response, the field names are a known set, and a whitelist of must-keep fields is steadier than watching a single key. On 7, do not silence the warning — some scripts set `$WarningPreference` globally or pass `-WarningAction SilentlyContinue`; the warning becomes invisible while the truncation still happens. That warning is the only signal 5.1 can never give you.

ConvertFrom-Json has no pitfall of its own: single-element arrays and empty arrays keep their array shape in both shells (measured: `items is array? True`, and an empty array does not collapse to `$null`); it does not silently truncate either — six-level nested JSON parses completely under both shells' defaults (5.1 has no -Depth parameter at all; 7 added it later). The pitfall is only on the serialization side.

## The rule

`ConvertTo-Json`'s `-Depth` defaults to 2: objects from the third level down raise no error, are not dropped — they are replaced by strings (pscustomobject becomes `"@{...}"`, hashtable becomes the type name), and **5.1 does not even warn**. Give `-Depth` enough headroom, and on 5.1 do not count on a tool to tell you — verify the key fields yourself.

---

Environment and reproduction: Windows build 26300.10251; Windows PowerShell 5.1.26100.10248, PowerShell 7.6.11; the probe script sits next to this article and was run once under each shell. Sources: PowerShell/PowerShell [#13692](https://github.com/PowerShell/PowerShell/pull/13692) (truncation warning, merged 2020-09-28), [#14830](https://github.com/PowerShell/PowerShell/pull/14830) (minimum depth 0, milestone 7.2.0-preview.5), [#16197](https://github.com/PowerShell/PowerShell/pull/16197) (maximum depth 100, merged 2021-10-28), github.com, accessed 2026-12-17.
