# PowerShell 5.1's three default encodings: `Out-File` writes UTF-16, `Set-Content` writes GBK, `Export-Csv` writes ASCII

The same line `"中文"` lands three different ways in Windows PowerShell 5.1: `"中文" > out.txt` gives UTF-16LE starting with `ff fe`, `Set-Content out.txt "中文"` gives GBK `d6 d0 ce c4`, and `Export-Csv` turns the two characters into two question marks, `3f 3f`.

In PowerShell 7 all three are UTF-8 without a BOM. Hand the files to Python and the first two throw `UnicodeDecodeError` in `json.load`, stuck on `0xff` and `0xd6`; the third does not throw, the data is simply gone.

I ran each of these forms once under each version: `ConvertTo-Json | Out-File` writes a `config.json` in UTF-16, and Python fails on the first line with `invalid start byte`; swap the same pipe to `| Set-Content` and it is GBK, and the error moves to `0xd6`. Two commands, two ways of going wrong.

## One `中文`, five ways to write it

Run these forms under both versions and read the head of the file:

| Form | 5.1 bytes | 5.1 encoding | 7 bytes | 7 encoding |
| --- | --- | --- | --- | --- |
| `"中文" > out.txt` | `ff fe 2d 4e 87 65` | UTF-16LE + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `"中文" \| Out-File out.txt` | `ff fe 2d 4e 87 65` | UTF-16LE + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `Set-Content out.txt "中文"` | `d6 d0 ce c4` | GBK (ACP 936) | `e4 b8 ad e6 96 87` | UTF-8 |
| `Out-File -Encoding utf8` | `ef bb bf e4 b8 ad` | UTF-8 + BOM | `e4 b8 ad e6 96 87` | UTF-8 |
| `[IO.File]::WriteAllText` | `e4 b8 ad e6 96 87` | UTF-8 | `e4 b8 ad e6 96 87` | UTF-8 |

`>` and `Out-File` are the same thing in 5.1: redirection is sugar for [Out-File](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/out-file), whose default encoding is `Unicode`, that is, UTF-16LE with a BOM. The UTF-8 row carries a BOM because 5.1's `-Encoding utf8` means "UTF-8 with a BOM" and offers nothing else; [about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding) says any Unicode encoding in Windows PowerShell carries a BOM, while 6 and up default to `utf8NoBOM`.

`Set-Content` keeps a different ledger: default `Default`, which lands on the system ANSI code page. `Get-Content` is its pair and also defaults to `Default` — look for a BOM first, and with no BOM decode as ANSI. This machine is 936, so `中` is written `d6 d0` and `文` is written `ce c4`. On a 1252 machine the same string through that encoder is `3f 3f` — two question marks, and `Set-Content` reports nothing, it just cannot write it.

## `Export-Csv`'s ASCII is not an encoding, it is dropped characters

`Export-Csv` in 5.1 defaults to `ASCII`. ASCII holds 128 characters and none of the Chinese ones fit. `@([pscustomobject]@{ name = "中文" }) | Export-Csv out.csv` writes a file of 14 bytes:

```text
"name"\r\n"??"\r\n
```

The two question marks stand for the two characters, bytes `3f 3f`. This is not "the encoding was off, convert it and move on" — the substitution happens at write time, and the Chinese is no longer anywhere in the file to recover. The same line in 7 is 18 bytes, with `"中文"` intact.

`ConvertTo-Json` makes the point better: it only turns the object into a string, and the encoding on disk is decided by whatever command follows the pipe. The same JSON through `Set-Content` is GBK, 27 bytes; through `Out-File` it is UTF-16LE, 52 bytes. Same filename, same content, and the byte count nearly doubles.

## 7 changed the defaults to UTF-8 without a BOM

PowerShell 7 unified the defaults above into `utf8NoBOM`, and `-Encoding utf8` no longer adds a BOM. A BOM now takes an explicit `utf8BOM`, and that value does not exist in 5.1 — 5.1's set holds only `unknown,string,unicode,bigendianunicode,utf8,utf7,utf32,ascii,default,oem`, and `utf8BOM` is rejected outright by parameter validation.

This is not "7 is more correct"; the two sides disagree. The same `.ps1` run under both versions writes files with different bytes; move a script maintained only on 5.1 to 7, and downstream readers that relied on the BOM (older Excel, some Windows tools) start reading UTF-8 as ANSI.

To settle which set of defaults you are holding, run `$PSVersionTable.PSVersion.Major`: 6 and above is UTF-8 without a BOM, 5.1 is not. When old and new shells coexist on the machine, pin this down before you touch anything — cheaper than guessing with a hex dump afterwards.

## Code page, file and pipeline are three separate ledgers

The first instinct is usually `chcp 65001`. On this machine, 5.1 with `chcp 65001` and then `Set-Content` still writes `d6 d0 ce c4`, GBK, 6 bytes. `chcp` changes the console's input and output code page; `Set-Content` uses .NET's `Encoding.Default`, the system ANSI code page. Not the same switch.

`$OutputEncoding` is a third ledger: it decides the encoding PowerShell uses when handing strings to an external program. In 5.1 the default is `us-ascii`:

```text
$OutputEncoding = us-ascii
"中文" | python -c "import sys; d=sys.stdin.buffer.read(); print(len(d), d.hex())"
-> 4 3f3f0d0a
```

Python receives two question marks. 7's `$OutputEncoding` is UTF-8, and the same pipe receives `e4b8ade69687`. Three ledgers, each covering its own stretch; changing one leaves the other two alone.

## Two more writers in the same family

`Export-Clixml` splits by version as well: 5.1 writes UTF-16LE with a BOM (starting `ff fe`, 566 bytes), 7 writes UTF-8 (286 bytes). Same object, same tree, and the files are nearly a factor of two apart.

`Start-Transcript` goes the other way: 5.1's log is UTF-8 with a BOM (starting `ef bb bf`), 7's has none. Same command, same output, different first three bytes.

## Four things the downstream reader sees

Hand the files written above to Python:

```text
data.json         utf-8   FAIL UnicodeDecodeError: 'utf-8' codec can't decode byte 0xd6 in position 17
data-outfile.json utf-8   FAIL UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0
export.csv        utf-8   OK text='"name"\r\n"??"\r\n'
append.txt        utf-8   '\ufeff中文\r\n中文\r\n'
```

`utf-8` and `utf-8-sig` both fail on the first two: `utf-8-sig` only strips a BOM at the front, it cannot handle UTF-16 and it cannot handle GBK. `json.load` with `utf-16` on the GBK file reports `truncated data` — the character count it decodes does not add up.

The third line does not raise. The Chinese in the CSV is already `??`; it reads in as two question marks and validation finds nothing.

Markdown is subtler. A `# Title` with a BOM renders in Python-Markdown as `<p>\ufeff# Title</p>` — not a heading but a paragraph that begins with an invisible character. TOML is the same: `tomllib.loads('\ufeffa = 1')` reports `Invalid statement (at line 1, column 1)`. Both formats require content from the first byte, and a BOM is not content.

Git treats UTF-16 as binary: `git diff --stat` shows `log.txt | Bin 10 -> 12 bytes`, with no lines and no content visible. Only the BOM-less UTF-8 copy gets line-level differences like `1 +`.

## Appending sews two encodings into one file

Worse than writing wrong is appending. 5.1's `Add-Content` still defaults to ANSI and `>>` still defaults to UTF-16, but both look only at whether the target file has a BOM: if it does, follow it; if not, write with their own default.

Write one BOM-less UTF-8 line, then append one line with `Add-Content`:

```text
e4 b8 ad e6 96 87 0d 0a  d6 d0 ce c4 0d 0a
```

The first 8 bytes are `中文` in UTF-8, the last 6 are `中文` in GBK. From then on the file is neither UTF-8 nor GBK. 5.1's `Get-Content` reads it as GBK, so the first line becomes `涓`, a private-use character and `枃`, while the second line's `中文` comes out right; 7's `Get-Content` reads it as UTF-8, so the first line is right and the second is four `�`; neither side throws. What throws is a strict decoder: Python on UTF-8 stops at `d6` in byte 8, on GBK at `ad` in byte 2. Read the whole file as UTF-16 and nothing throws either, the first line just turns to garbage. Which byte is wrong depends on which decoder you bring.

`>>` is more direct. Write one BOM-less UTF-8 line, then `>>` one line:

```text
e4 b8 ad e6 96 87 0d 0a  2d 4e 87 65 0d 00 0a 00
```

The second half, `2d 4e 87 65`, is `中文` in UTF-16LE, and `0d 00 0a 00` is its line break. The first half is still UTF-8. One file, two lines, two encodings.

7's `>>` runs the other way: appending to a UTF-16 log left behind by 5.1, it reads the whole file and writes it back as UTF-8. The file goes from 10 bytes to 16, and every line changes. If that log is in Git, this one append is a whole-file rewrite.

## Write the encoding out in full

Of these forms only `[IO.File]::WriteAllText` behaves the same under both versions: UTF-8, no BOM, no trailing newline. To get the same result in 5.1 you can also `Set-Content` and then strip the BOM, or go straight to .NET:

```powershell
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText($path, $text, $utf8)
```

For a BOM, flip it: `[Text.UTF8Encoding]::new($true)`; in 7 you can also write `-Encoding utf8BOM`.

When reading, do not trust the default: 5.1's `Get-Content` decodes BOM-less UTF-8 as ANSI and reads `中文` as three garbage characters; 7's `Get-Content` decodes GBK as UTF-8 and turns every byte into a `U+FFFD`. Same file, two versions, two different ways of being wrong.

Reading back needs the encoding written out just the same. In 5.1, `Get-Content -Encoding utf8` reads BOM-less UTF-8; leave it off and you get ANSI. Reading 5.1's GBK output in 7 needs a code page name: `-Encoding 936` is accepted in 7 and rejected in 5.1 — 5.1's set holds names like `Default`, `Oem`, `Unicode`, with no numbers and no `ansi`.

`Export-Csv` in 5.1 has to be given `-Encoding UTF8` explicitly, or the Chinese turns into question marks; and before `ConvertTo-Json` reaches disk, decide who is writing it.

## Self-check: read the first four bytes

No need to memorise which command defaults to what. Write a file and read its head:

```powershell
$p = Join-Path $env:TEMP 'enc.txt'
'中文' | Out-File $p
$b = [IO.File]::ReadAllBytes($p)[0..3]
($b | ForEach-Object { $_.ToString('x2') }) -join ' '
```

`ff fe` is UTF-16LE, `ef bb bf` is UTF-8 with a BOM, `e4 b8 ad` is `中` in UTF-8, `d6 d0` is GBK. Four bytes are enough to say who wrote the file and how the downstream should read it.

The first two bytes are the writer's signature: `ff fe` is 5.1's redirection, `ef bb bf` is UTF-8 with a BOM, and GBK has nothing at all — the one with no BOM is the hardest to recognise.
