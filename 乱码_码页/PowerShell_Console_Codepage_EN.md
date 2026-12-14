# UTF-8 Chinese in native command output reads as mojibake in both PowerShell 5.1 and 7: chcp 65001 does not help

In a real terminal, have python print the 18 UTF-8 bytes of "中文输出测试" verbatim; what PowerShell captures is these 9 characters (measured; Windows PowerShell 5.1 and PowerShell 7 give the same output):

```
U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
```

One of them, U+E15F, is in the private use area and may show up on screen as just an empty box. Chinese commit messages in `git log` fall to it too — measured, the 12 UTF-8 bytes of "中文提交" come out as 6 characters: `U+6D93 U+E15F U+6783 U+93BB U+612A U+6C26`.

The answer in one sentence: PowerShell decodes the bytes of native command output into strings with `[Console]::OutputEncoding`, and on a Chinese-language system this value defaults to `gb2312` — UTF-8 bytes get decoded as GBK, so of course they come out as mojibake. The fix is also one line: `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. The counterintuitive part is `chcp 65001`: it does not change this value; the measurements are in the "chcp 65001" section below.

The machine is Windows 11 26H2 (build 26300.10251), `powershell` 5.1.26100.10248, `pwsh` 7.6.11, git 2.55.0.windows.3, python 3.12.14, console code page 936. Every number in this piece comes from the probe script [probe-codepage.ps1](probe-codepage.ps1) in this directory: pure ASCII, runs under both shells, `-Mode` picks the scenario, `-Tag` separates the output files.

## Reproduce it in a real terminal

This has to run in a real terminal window. In redirected sessions (CI, piped output capture), `[Console]::OutputEncoding` is always `utf-8` and the mojibake cannot be reproduced — this is also one answer to "Why some people are fine on some machines", at the end of this piece.

In your own terminal, two commands are enough:

```powershell
[Console]::OutputEncoding.WebName
# gb2312
python -c "import sys;sys.stdout.buffer.write(bytes.fromhex('e4b8ade69687e8be93e587bae6b58be8af95'))"
# what appears on screen: the 9 mojibake characters from the top of this article
```

The first line reads the decoder this window is using; the second has python bypass every text layer and write out the 18 UTF-8 bytes of "中文输出测试" directly. If what you read is not `gb2312`, your machine is already in one of the "fine" states described in "Why some people are fine on some machines" below. To see the code points, capture into a variable and expand:

```powershell
$x = python -c "import sys;sys.stdout.buffer.write(bytes.fromhex('e4b8ade69687e8be93e587bae6b58be8af95'))"
([int[]][char[]]$x | ForEach-Object { 'U+{0:X4}' -f $_ }) -join ' '
```

With git there is a more everyday reproduction: in any repository that already has Chinese commit messages, run `git log --oneline` and the message part is mojibake. The "Back to git" section has the measured code points.

To see everything at once, run the probe in your own terminal (the child process inherits this real console):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File probe-codepage.ps1 -Mode base -Tag me
Get-Content (Join-Path $env:TEMP 'yan-cpg-me.txt')
```

## Decoding follows one value

Where does the mojibake happen? Not on the screen, and not in git. The full path by which PowerShell receives native command output: the command writes bytes into a pipe, PowerShell reads the pipe and decodes the bytes into a string according to `[Console]::OutputEncoding`, and the string goes to variables and to the screen. The mojibake is born at the decoding step; by the time it reaches the screen it is already settled.

The probe's default-state output (mode `base`; 5.1 and 7 match item by item except for the Shell line):

```
Mode: base
Shell: 5.1.26100.10248
Console.OutputEncoding: gb2312
chcp: 活动代码页: 936
utf8-bytes codepoints: U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
utf8-bytes equals expected: False
gbk-bytes codepoints: U+4E2D U+6587
gbk-bytes equals expected: True
```

The probe has python print two kinds of bytes: the first is those 18 bytes of UTF-8 from the top of the article, the second is `d6 d0 ce c4` — the four GBK-encoded bytes of "中文". The result says it all: UTF-8 decodes into 9 mojibake characters; GBK decodes cleanly, into `U+4E2D U+6587`. The 18 bytes come out as 9 characters because GBK works in double bytes: 18 bytes make exactly 9 pairs, one character per pair, with no byte left over.

So this is not "PowerShell cannot read Chinese"; it is that the decoder is GBK: give it GBK and it reads correctly, give it UTF-8 and it reads mojibake. Every native command that outputs UTF-8 bytes goes through this path; both shells behave identically, and PS7 has not automatically fixed this direction.

## chcp 65001: the console changes, this value does not

The first reaction is always `chcp 65001`. Measured by the probe (mode `chcp`: run chcp 65001 first, then read `[Console]::OutputEncoding` for the first time):

```
chcp before: 活动代码页: 936
chcp after: Active code page: 65001
Console.OutputEncoding after chcp: gb2312
utf8-bytes-after-chcp codepoints: U+6D93 U+E15F U+6783 U+6748 U+64B3 U+56AD U+5A34 U+5B2D U+762F
utf8-bytes-after-chcp equals expected: False
```

The console code page really did change — chcp's own readback says 65001 — but `[Console]::OutputEncoding` is still `gb2312`, and the mojibake characters it decodes are character-for-character identical to before. The probe reads the value for the first time only after chcp, and what it reads is still the old value.

On the console side there are actually two code pages: an input code page and an output code page, read directly with two kernel32 functions (the probe's mode `cp` does exactly that):

```powershell
Add-Type -Name K32 -Namespace W -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint GetConsoleCP(); [DllImport("kernel32.dll")] public static extern uint GetConsoleOutputCP();'
[W.K32]::GetConsoleCP(); [W.K32]::GetConsoleOutputCP()
```

The probe takes a snapshot at each step (both shells identical):

| When | GetConsoleCP (input) | GetConsoleOutputCP (output) | [Console]::OutputEncoding |
| --- | --- | --- | --- |
| console default | 936 | 936 | gb2312 |
| after `chcp 65001` | 65001 | 65001 | gb2312 |
| after `chcp 936` back | 936 | 936 | gb2312 |
| after the setter (next section) | 936 | 65001 | utf-8 |

chcp moves both code pages but does not touch the value .NET reads; the setter moves the value .NET reads and, in passing, brings the output code page to 65001 while the input code page stays at 936. One more trap is hidden here: chcp's readback does not represent the output code page — after the setter, chcp still reports 936, agreeing with GetConsoleCP, while the output code page is already 65001 by then. To see the output code page use GetConsoleOutputCP; do not treat chcp's readback as its witness.

## The fix is one line

The setter's measured output (mode `setenc`; both shells identical):

```
Console.OutputEncoding after setter: utf-8
chcp after setter: Active code page: 936
utf8-bytes-after-setter codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes-after-setter equals expected: True
gbk-bytes-after-setter codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes-after-setter equals expected: False
```

The UTF-8 bytes decode correctly right away: `U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5`, which is "中文输出测试". But note the last two lines: the four GBK bytes that used to decode correctly now come out as 3 `U+FFFD`. **This value takes only one side** — the default console stands on the GBK side, the setter stands on the UTF-8 side: after setting it, tools that output UTF-8 work, and tools that output GBK turn to mojibake instead. git outputs UTF-8 (measured, see "Back to git"); whether a given tool emits UTF-8 or GBK, capture it once and look at the code points to know.

The setter's scope is the current process: it takes effect only in the current window, dies when the window closes, and new windows re-initialize from the console default (a window on code page 936 defaults to `gb2312`). To make it permanent, write it into a profile: `$PROFILE` has four paths (AllUsersAllHosts, AllUsersCurrentHost, CurrentUserAllHosts, CurrentUserCurrentHost); write this line into `$PROFILE.CurrentUserAllHosts` and every new window for the current user boots with this value from then on. Before writing it, decide whether you accept the trade-off from the previous paragraph — if the same window still runs tools that output GBK, they will be the ones showing mojibake afterwards.

## Back to git

The probe's mode `git`: creates a temporary repository, commits a Chinese message (the probe is pure ASCII; the message "中文提交" is built from code points), captures `git log --oneline`, runs the setter, and captures once more (both shells identical):

```
git message part codepoints (before fix): U+6D93 U+E15F U+6783 U+93BB U+612A U+6C26
git message part equals (before fix): False
git message part codepoints (after setter): U+4E2D U+6587 U+63D0 U+4EA4
git message part equals (after setter): True
```

Before the fix the message part is 6 mojibake characters — the 12 UTF-8 bytes of "中文提交" decoded two bytes at a time as GBK; after the setter it is the original `U+4E2D U+6587 U+63D0 U+4EA4`. git outputs UTF-8 bytes: the same output, decoded as UTF-8, restores the original text. The probe deletes the temporary repository when done.

## Why some people are fine on some machines

The same script shows mojibake in the terminal but is fine in CI. Measurement shows at least two roads lead to "fine", and on both `[Console]::OutputEncoding` is `utf-8` from the start.

First, the console is already 65001 when PowerShell starts. Run `chcp 65001` in cmd first, then start powershell; the probe's `base` mode output (both shells identical):

```
Console.OutputEncoding: utf-8
chcp: Active code page: 65001
utf8-bytes codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes equals expected: True
gbk-bytes codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes equals expected: False
```

The value is born utf-8, so UTF-8 output is naturally correct — the cost is as seen in the previous section: GBK output decodes to `U+FFFD`.

Second, the session has no console at all. When output is redirected to a pipe, `[Console]::OutputEncoding` is always `utf-8`. The same probe script run directly (inheriting the pipe) and run with `Start-Process` to create a real console give two sets of results; the former's output:

```
Console.OutputEncoding: utf-8
chcp: Active code page: 936
utf8-bytes codepoints: U+4E2D U+6587 U+8F93 U+51FA U+6D4B U+8BD5
utf8-bytes equals expected: True
gbk-bytes codepoints: U+FFFD U+FFFD U+FFFD
gbk-bytes equals expected: False
```

Same script, same python; the only difference is whether the session has a console: with one it is `gb2312` and mojibake; without one it is `utf-8` and correct. CI-style scenarios that capture output through a pipe take the second road — so the same script showing mojibake in the terminal and being fine in CI is not a different machine, it is a different session.

Four session types, one table (all measured, both shells identical):

| Session | [Console]::OutputEncoding | UTF-8 output | GBK output |
| --- | --- | --- | --- |
| real console, code page 936 (default) | gb2312 | mojibake | correct |
| console already 65001 before launch | utf-8 | correct | 3 × U+FFFD |
| redirected session (pipe capture) | utf-8 | correct | 3 × U+FFFD |
| setter run in the current window | utf-8 | correct | 3 × U+FFFD |

The reverse direction is another ledger: what encoding PowerShell uses when handing strings to native commands is decided by `$OutputEncoding` — 5.1 defaults to us-ascii, 7 to utf-8. The differences and consequences are in [PowerShell 5.1's three default encodings](../写出编码_powershell/PowerShell_File_Write_Encoding_EN.md), the other half of the same road.

The criterion in one sentence: **in a real terminal, read `[Console]::OutputEncoding.WebName`; whatever it reads, the decoding follows**. If it reads `gb2312`, UTF-8 output is necessarily mojibake and chcp cannot change it; if you want it to decode as UTF-8, set the value to UTF8 yourself — one line, effective in the current window.