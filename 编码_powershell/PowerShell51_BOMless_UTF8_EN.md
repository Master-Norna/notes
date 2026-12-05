# PowerShell 5.1 reads a BOM-less UTF-8 .ps1 as GBK: `E:\项目` becomes `E:\椤圭洰`, and an odd number of Chinese characters swallows the next one

A UTF-8 file without a BOM, first line `$Dir = 'E:\项目\Note'`. The same file: `$Dir` is `E:\项目\Note` in `pwsh` 7, and `E:\椤圭洰\Note` in `powershell.exe`. `Test-Path` returns False, the script reports nothing, runs to the end, and does nothing.

Change that line to `'新建文件夹'` and it will not even parse. The error is `The string is missing the terminator: '.`, and the line number it points at is the next one.

Two symptoms, one cause: Windows PowerShell 5.1 decodes a script file with the system ANSI code page — GBK (936) on a Simplified Chinese machine — while PowerShell 7 uses UTF-8. A Chinese character is three bytes in UTF-8 and two in GBK, and once the two groupings drift out of step, the half byte left over at the end swallows the byte after it: swallow a quote and parsing fails, swallow a backslash and the path changes, swallow anything and nothing is reported.

The machine is Windows 11 26100: `powershell.exe` 5.1.26100.9818, `pwsh` 7.6.10.

## Two `powershell.exe` files, not one engine

`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` is 5.1, running on .NET Framework (CLR 4.0.30319); `C:\Program Files\PowerShell\7\pwsh.exe` is 7.6.10, running on .NET 10 (10.0.15 as measured). The two code lines split in 2018 and have evolved separately since, and their defaults for reading scripts, writing files and reading text do not agree on a single one.

Start with reading a script. 7 assumes the source file is UTF-8; 5.1 assumes the system ANSI code page, [GBK (936)](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers) on a Simplified Chinese machine. This is written down in [about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): if a script uses non-ASCII characters, save it as UTF-8 with a BOM; without a BOM, Windows PowerShell interprets it with the legacy ANSI code page.

## One file, two engines, two readings

Build a minimal one: a single line, a string containing Chinese, saved as UTF-8 without a BOM.

```
# C:\tmp\t.ps1
$Dir = 'E:\项目\Note'
```

Write it with `[IO.File]::WriteAllText($path, $src, [Text.UTF8Encoding]::new($false))` — that `$false` means "no BOM". Notepad and VS Code save this shape by default.

The following only parses the file and does not execute it, so it touches no paths:

```powershell
$t = $null; $e = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    'C:\tmp\t.ps1', [ref]$t, [ref]$e)
$ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.StringConstantExpressionAst] },
             $true) | ForEach-Object { $_.Value }
"PARSE_ERRORS=$($e.Count)"
```

Run it once under each engine, same file:

```
5.1 → E:\椤圭洰\Note
7   → E:\项目\Note
```

`PARSE_ERRORS` is 0 on both sides. The syntax is fine, the value is wrong — which is what makes this hard to find: the script "succeeds".

`E:\椤圭洰\Note` is not a random corruption. `项` is `E9 A1 B9` in UTF-8 and `目` is `E7 9B AE`; the six bytes sit together, and GBK reads one character from every two bytes starting at `E9`: `E9A1` is `椤`, `B9E7` is `圭`, `9BAE` is `洰`. Three characters out of six bytes, nothing left over, nothing short, so the backslash and `Note` stay intact — only the path now names a different directory.

## Three bytes per character, two per character in GBK, and the drift starts at the third

![The same bytes: UTF-8 cuts three at a time, GBK cuts two, and once out of step the leftover byte swallows the backslash](assets/fig1_bytes.png)

Three bytes per character against two: the least common multiple of 3 and 2 is 6. Every two Chinese characters the two sides line up again; write a third and the GBK side has half a byte too many, and must borrow one from what follows.

Whichever byte it borrows is the one that suffers. This time it was the closing quote.

Count the Chinese characters from 1 to 6, save each in its own file and parse each:

| Source | Characters | 5.1 reads | Parse errors |
| --- | --- | --- | --- |
| `'中'` | 1 | `涓?` | 1 |
| `'中文'` | 2 | `涓` + one private-use character + `枃` | 0 |
| `'文件夹'` | 3 | `鏂囦欢澶?` | 1 |
| `'新建文件'` | 4 | `鏂板缓鏂囦欢` | 0 |
| `'新建文件夹'` | 5 | `鏂板缓鏂囦欢澶?` | 1 |
| `'新建文件夹备'` | 6 | `鏂板缓鏂囦欢澶瑰` | 0 |

Odd counts leave half a byte, even counts divide cleanly. Everyday code has both: `备份目录` (4) and `测试报告` (4) are fine, `新建文件夹` (5) and `日志归档表` (5) are not. In one project some scripts work and others are garbage, and the difference can be that one directory name happens to be four characters long.

## Where the swallowed byte lands

The trailing byte of a GBK pair may be `0x40`–`0x7E` or `0x80`–`0xFE`, which includes the backslash `0x5C`, upper- and lowercase letters, and most of the Chinese block. Anything outside that range — the quote `0x27`, the dot `0x2E`, digits `0x30`–`0x39`, the space `0x20` — becomes `?`, swallowed just the same.

Four outcomes, all measured:

| Source | 5.1 reads | Where that byte went |
| --- | --- | --- |
| `'D:\报告\2026'` | `D:\鎶ュ憡\2026` | two characters, aligned, the path is merely wrong |
| `'D:\新文件2026'` | `D:\鏂版枃浠?026` | the digit `2` is taken as a trailing byte, the year loses a digit |
| `'D:\新文件.csv'` | `D:\鏂版枃浠?csv` | the dot is eaten, `.csv` becomes `csv` |
| `新建文件夹\out` | `鏂板缓鏂囦欢澶筡out` | `B9` and the backslash `5C` form one character, two path segments merge into one |
| `'中'` | `涓?` with the closing quote gone | the quote is eaten, the string runs into the next line |

The first four report nothing. A glued extension, merged path segments, a year one digit short — the script runs, and what fails later is some step reporting "file not found". Only the fifth raises, and the message itself is garbage — the line number points at the next line, because the parser has to keep scanning for the next quote before it knows where the string ends.

One string with an odd number of Chinese characters is enough to throw off quote pairing for the rest of the file; `PARSE_ERRORS` then reports several errors, all pointing at the wrong lines. When that happens, do not search by line number — look at the first piece of Chinese in the file.

## At runtime it is down to an exit code

`Test-Path` gets the wrong string and answers False:

```powershell
Test-Path 'E:\项目\Note'   # True
Test-Path 'E:\椤圭洰\Note'   # False
```

Then `Get-ChildItem -LiteralPath` hits a path that does not exist, which is a non-terminating error: the script does not stop, keeps going, and either does nothing at all or "helpfully" writes an empty file somewhere along the way.

What the caller sees is the exit code. Two measured paths:

- On a parse failure, `powershell.exe` writes the error to stderr and the process returns 1.
- When the command parses and the last command fails, also 1. `powershell.exe -NoProfile -Command 'Get-ChildItem C:\nope; "done"'` returns 0; drop `"done"` and it returns 1 — success is whatever the last command did.

Schedulers and `Start-Process -Wait -PassThru` usually read only ExitCode and ignore stderr. So a Chinese directory name takes the whole thing down, the log line is empty, and all that is left is a 1. That is how I hit it the first time: an elevation script exiting 1 under 5.1 with nothing printed, and the same file passing on the first run under `pwsh`.

## One machine, two generations of PowerShell, four defaults that all differ

Reading a script is one cell of the table. Four actions, each measured, writing down the bytes that actually land:

| Action | Windows PowerShell 5.1 | PowerShell 7 | Bytes |
| --- | --- | --- | --- |
| Read a BOM-less `.ps1` | ANSI (GBK) | UTF-8 | — |
| `Get-Content` on BOM-less text | ANSI (GBK) | UTF-8 | — |
| `Out-File` / `>` | UTF-16LE with BOM | UTF-8 without BOM | `FF FE` vs `E4 B8 AD E6 96 87` |
| `Set-Content`, new file | ANSI (GBK) | UTF-8 without BOM | `D6 D0 CE C4` vs `E4 B8 AD E6 96 87` |

Writing the same two characters `中文`, four actions produce three different byte sequences.

These defaults trip over each other: 7 writes BOM-less UTF-8 by default, and 5.1 reads that as garbage; 5.1's `Out-File` writes UTF-16LE by default, which 7 reads correctly because of the BOM, but every ASCII character in it is followed by a `0x00`, so git treats the file as binary and diff shows nothing; 5.1's `Set-Content` writes GBK, and 7 reads it as UTF-8, showing a row of `�`.

## `chcp 65001` does not help; a BOM does

`chcp 65001` changes the console code page, not the ANSI code page the engine uses to read files. Ask again after switching, inside 5.1:

```powershell
powershell.exe -NoProfile -Command 'chcp 65001 > $null; [Text.Encoding]::Default.WebName'
```

It answers `gb2312`, while `[Console]::OutputEncoding` does become `utf-8`. So `chcp` fixes garbage on screen, not garbage inside scripts.

What works is the BOM. The same `$Dir = 'E:\项目\Note'`, saved as UTF-8 with a BOM and parsed again: `errors=0`, the value is `E:\项目\Note`. 7 honours the BOM too; both sides agree.

To add a BOM to a file that already exists:

```powershell
$f = 'D:\script\backup.ps1'
$text = [IO.File]::ReadAllText($f, [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($f, $text, [Text.UTF8Encoding]::new($true))
```

Decode as UTF-8 when reading, write with `new($true)`, and the file grows the three bytes `EF BB BF`. Parse it again and 5.1 now reads `E:\项目\Note`. The premise is that the file was UTF-8 to begin with — run this on a GBK file and it will be decoded as broken UTF-8 into `?`, and written back genuinely broken; transcode first.

The other direction needs care too: reading a text file someone else produced, 5.1 needs `Get-Content -Encoding UTF8`, 7 does not (that is its default). The same data file: 5.1 without the argument reads `椤圭洰=Note`, with it reads `项目=Note`.

The system-wide option is to switch the ANSI code page to 65001 entirely (the Beta setting). Afterwards 5.1 does read correctly, at the cost of switching the code page for every program on the machine that reads files as ANSI — old installers, some CAD and accounting software are on that list. Changing a machine's code page for a few scripts is not a good trade.

## Scan your own repository

The files to fix are one class: `.ps1` with non-ASCII bytes and no BOM. The script below saves as `scan-ps1-encoding.ps1` and uses ASCII only — if it carried Chinese without a BOM, 5.1 would be the first to misread it.

```powershell
# List .ps1 files that PowerShell 5.1 reads with the wrong encoding.
# 5.1 decodes a BOM-less file as the ANSI code page; 7 as UTF-8.
# Usage: .\scan-ps1-encoding.ps1 -Path D:\script [-All]

param([string]$Path = '.', [switch]$All)

$n = 0; $bom = 0; $listed = @()
Get-ChildItem -LiteralPath $Path -Recurse -File -Filter *.ps1 -ErrorAction SilentlyContinue | ForEach-Object {
    $n++
    $b = [IO.File]::ReadAllBytes($_.FullName)
    $u8  = $b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF
    $u16 = $b.Length -ge 2 -and (($b[0] -eq 0xFF -and $b[1] -eq 0xFE) -or ($b[0] -eq 0xFE -and $b[1] -eq 0xFF))
    $kind = if ($u16) { 'utf16-BOM' } elseif ($u8) { 'utf8-BOM' } else { 'no-BOM' }
    if ($kind -ne 'no-BOM') { $bom++ }
    $nonAscii = $false
    for ($i = 0; $i -lt $b.Length; $i++) { if ($b[$i] -gt 0x7F) { $nonAscii = $true; break } }
    if ($nonAscii -and ($All -or $kind -eq 'no-BOM')) {
        $listed += '{0}  {1}' -f $kind, $_.FullName
    }
}
'{0} .ps1 scanned, {1} with a BOM, {2} listed' -f $n, $bom, $listed.Count
$listed
```

The first line carries three numbers: how many files were scanned, how many have a BOM, how many made the list. The list holds only what needs fixing: pure ASCII is skipped, BOMs are skipped; add `-All` to include them, which is how you confirm what has already been handled. The list is a snapshot — write a new `.ps1` without a BOM and it appears on the next run.

Two routes, pick one and stay on it:

- If the script must run under 5.1, save it as UTF-8 with a BOM, and do not let git turn it into a BOM-less file.
- If it is yours alone, use `pwsh` everywhere — schedulers, shortcuts, `Start-Process` — with the full path `C:\Program Files\PowerShell\7\pwsh.exe`, never `powershell`.

The worst case is the third: written under 7 (no BOM), run with `powershell` (GBK), with a commit and a machine change in between, and nobody remembers how it was saved.

A `.ps1` with Chinese in it, if it must run under `powershell.exe`, has to carry a BOM; that is the only self-declaration 5.1 recognises.
