# npm fails with "running scripts is disabled": PowerShell resolved npm to npm.ps1

Type `npm -v` and get this (measured: a child process with `-ExecutionPolicy Restricted`):

```
npm: 无法加载文件 D:\Program Files\npm.ps1，因为此系统上已禁用脚本运行。有关详细信息，请参阅 https://go.microsoft.com/fwlink/?LinkID=135170. 处的 about_Execution_Policies。
```

Windows PowerShell 5.1 says the same thing in English; the error ID is `PSSecurityException`:

```
npm : File D:\Program Files\npm.ps1 cannot be loaded because running scripts is disabled on this system. For more information, see about_Execution_Policies at https:/go.microsoft.com/fwlink/?LinkID=135170.
    + CategoryInfo          : SecurityError: (:) [], PSSecurityException
    + FullyQualifiedErrorId : UnauthorizedAccess
```

The answer in one sentence: in PowerShell, the name `npm` resolves to `npm.ps1` — it is a script, not a batch file; scripts have to pass two gates, the execution policy and the download mark, while PowerShell declines to pick up the `npm.cmd` sitting in the same directory. In a hurry, `npm.cmd -v` gets you past it.

The machine is Windows 11 26H2 (build 26300.10251), `powershell.exe` 5.1.26100.10248, `pwsh` 7.6.11, node v22.23.3, npm 10.9.9. The local execution policy is RemoteSigned, `npm.ps1` carries no download mark, and `npm -v` works here; what gets bitten are machines defaulting to Restricted, machines locked by a corporate GPO, and scripts you downloaded that carry the mark.

## Why npm lands on npm.ps1

When you type `npm`, this is what PowerShell actually picks up; `Get-Command npm -All` lists all three:

```
CommandType    Name    Version Source
-----------    ----    ------- ------
ExternalScript npm.ps1         D:\Program Files\npm.ps1
Application    npm.cmd 0.0.0.0 D:\Program Files\npm.cmd
Application    npm     0.0.0.0 D:\Program Files\npm
```

Three files in the same directory: a PowerShell script, a batch file, and a bash script (the extensionless `npm`, whose header comment says it is for cygwin/mingw-style shells). PowerShell picks up the script.

Why does .ps1 beat .cmd? Build a pair of comparison files: put `foo.ps1` and `foo.cmd` in the same directory, and put that directory at the front of PATH:

```powershell
mkdir $env:TEMP\foo-prec
Set-Content $env:TEMP\foo-prec\foo.cmd '@echo FROM-CMD'
Set-Content $env:TEMP\foo-prec\foo.ps1 'Write-Output FROM-PS1'
$env:PATH = "$env:TEMP\foo-prec;" + $env:PATH
(Get-Command foo).Source
foo
```

Both 5.1 and 7 resolve to `foo.ps1`, and running `foo` outputs `FROM-PS1`. Now look at `PATHEXT` — there is no `.PS1` in it:

```
COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC;.CPL
```

So this is not a PATHEXT ordering issue. PowerShell scans PATH directory by directory; within the same directory `.ps1` beats `.cmd` (`.bat` loses too). Across directories it is the other way round: put `foo.cmd` in one directory and `foo.ps1` in another, and whichever directory comes first in PATH wins; swap the two directories and the winner swaps with them. The rule in one sentence: **which directory wins first is decided by the PATH order; within one directory, .ps1 beats .cmd**.

`npx` behaves the same and resolves to `npx.ps1`. yarn and pnpm are not installed on this machine; not tested.

## Gate 1: the execution policy

The [about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) documentation says Restricted is the default execution policy for Windows clients — it "permits individual commands, but doesn't allow scripts"; when every scope is Undefined, Restricted is what takes effect. Restricted blocks PowerShell scripts — .ps1, .psm1, .ps1xml, profile files; `.cmd` is a batch file, not on that list, and the gate does not exist for it.

There is also the corporate GPO: with the "Turn on Script Execution" policy set to disabled, scripts do not run — equivalent to Restricted, and it overrides the policy of every scope; setting CurrentUser to RemoteSigned yourself does not override it. Errors like this are rarely npm changing by itself; more often the machine changed: a new computer with nothing set is Restricted, and a corporate domain policy update can switch script execution off entirely.

Reproducing this needs no system setting change — just start a child process:

```powershell
powershell -NoProfile -ExecutionPolicy Restricted -Command "npm -v"
```

Exit code 1, and the error is the 5.1 block from the top of the article. Same child process, command swapped to `npm.cmd -v`:

```powershell
powershell -NoProfile -ExecutionPolicy Restricted -Command "npm.cmd -v"
# 10.9.9
```

The batch file passes as usual. The same npm called from cmd.exe also passes: cmd resolves by PATHEXT — in the table from the previous section there is no `.PS1`, so it picks up `npm.cmd`; measured, `cmd /c npm -v` outputs 10.9.9. This gate exists only on PowerShell's load path.

If the policy is AllSigned, npm.ps1 is blocked the same way — it is not signed; on both shells the measured exit code is 1, and the message changes to `not digitally signed`, the same sentence as the MOTW gate in the next section.

While here, the local policy list:

```
        Scope ExecutionPolicy
        ----- ---------------
MachinePolicy       Undefined
   UserPolicy       Undefined
      Process          Bypass
  CurrentUser    RemoteSigned
 LocalMachine       Undefined
```

On this machine (5.1), CurrentUser is RemoteSigned and both GPO levels are Undefined; Process shows Bypass because the repro process was started with `-ExecutionPolicy Bypass`. In 7, RemoteSigned sits at the LocalMachine level.

The scopes also have a precedence order: the two GPO levels (MachinePolicy/UserPolicy) override everything; below them Process beats CurrentUser, and CurrentUser beats LocalMachine. If `Set-ExecutionPolicy` returns successfully but the effective policy does not change, check GPO first, then whether a higher-precedence scope is covering it.

## Gate 2: the download mark, MOTW

RemoteSigned does not block local scripts, but it blocks unsigned scripts downloaded from the Internet. The documentation says: programs like IE and Edge attach an alternate data stream (ADS) to downloaded files, marking them as coming from the Internet; the mark is called `Zone.Identifier`, and the `ZoneId=3` line inside it means Internet.

Attach the mark to a harmless script and run it:

```powershell
$p = "$env:TEMP\hello.ps1"
Set-Content -LiteralPath $p -Value 'Write-Output ("OK-RAN")' -Encoding ASCII
Set-Content -LiteralPath $p -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3`r`n"

powershell -NoProfile -ExecutionPolicy RemoteSigned -File $p
# blocked: not digitally signed, exit code 1

Unblock-File -LiteralPath $p
powershell -NoProfile -ExecutionPolicy RemoteSigned -File $p
# OK-RAN, exit code 0
```

The marking above is done with `Set-Content -Stream`, simulating the stream a browser download writes.

Both shells block it in measurement. 5.1 reports `The file ... is not digitally signed. You cannot run this script on the current system.`; 7 reports `文件 ... 未进行数字签名。无法在当前系统上运行此脚本。` ("the file ... is not digitally signed; you cannot run this script on the current system.") — a different sentence from gate 1's `running scripts is disabled`.

Two details. First, the decisive part is the `ZoneId=3` line: a `Zone.Identifier` stream without that line does not trigger the block — the first version of the repro script left it out and did not reproduce; adding it brought the block back. Second, not every downloader marks files: the documentation names `curl.exe`, `Invoke-RestMethod`, and `Invoke-WebRequest`; files downloaded with them may carry no mark.

To check whether a file carries the mark, `Get-Item`'s `-Stream` parameter reads it directly: a marked file queried with `-Stream Zone.Identifier` returns the `[ZoneTransfer]` and `ZoneId=3` content; an unmarked file queried with `-Stream *` shows only the default stream `:$DATA`.

The local `npm.ps1` carries no mark, so this machine's RemoteSigned does not block it; this gate bites scripts you downloaded from a browser.

## Two messages, one way around

![Typing npm: resolution lands on npm.ps1; Restricted and MOTW are two independent gates, each reporting its own message; npm.cmd is the way around both gates](assets/fig1_resolution_gates.png)

| Trigger | 5.1 message | 7 message | Fix |
| --- | --- | --- | --- |
| Execution policy Restricted (client default or GPO disabled) | running scripts is disabled | 已禁用脚本运行 | `npm.cmd` or change the policy |
| Execution policy AllSigned (npm.ps1 is not signed) | not digitally signed | 未进行数字签名 | `npm.cmd` |
| RemoteSigned and the file carries MOTW (ZoneId=3) | not digitally signed | 未进行数字签名 | `Unblock-File` |

The language of the error is not fixed either: on this machine the 5.1 child process has CurrentUICulture en-US and 7 has zh-CN, so 5.1 reports English and 7 reports Chinese. When searching for the error, search in both languages.

When you hit this error, three commands locate it: `Get-Command npm` shows what it resolved to, `Get-ExecutionPolicy` shows which policy is in effect, and `Get-Item -Stream Zone.Identifier` shows whether the file carries the mark.

## Four ways out, each with its boundary

| Fix | What it changes | Boundary |
| --- | --- | --- |
| Write `npm.cmd` | how the command is written | passes both gates; but costs two extra characters on every call |
| `Unblock-File` | the download mark on a single file | opens only the MOTW gate; no effect on Restricted |
| `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | this user's script rules, written to the registry | the MOTW gate stays; on GPO machines it does not override |
| Child process `-ExecutionPolicy Bypass` | the policy of one session | gone when the window closes |

Which one to pick depends on which gate you hit and whose machine it is. Against MOTW, `Unblock-File` is the fix that matches the cause; the mark travels with the file, and once unblocked the same file is no longer stopped — in the measurement above, unblocking let it run. Against Restricted on your own machine, RemoteSigned is a common configuration for development boxes — the documentation's position is that the execution policy is defense in depth, not a security boundary; it still blocks unsigned scripts downloaded from the Internet and lets local scripts through. On company machines the policy is usually locked by GPO; the setting command can succeed while the effective policy stays unchanged; in that case `npm.cmd` is the way that needs no one's permission.

## Ask what it resolved to first

The error only says the script is disabled; it does not say why this command became a script. `Get-Command npm` gives the other half: if it resolves to `npm.ps1`, the gates apply; if it resolves to `npm.cmd`, the gates do not concern it. Knowing that half is what gives you the choice between changing the policy and changing the call.