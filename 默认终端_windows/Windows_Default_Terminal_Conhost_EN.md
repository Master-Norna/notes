# Every console back to a conhost black box: the `wt.exe` alias is gone, and so are the two GUIDs under `%%Startup`

One day new console windows were all black boxes. `cmd` from Win+R, a terminal opened in Explorer, a terminal button in the editor — all landed in conhost. `wt` did not resolve either, reporting that it is not recognized as an internal or external command.

No error, no dialog. Just Windows 10 again.

Since Windows 11 22H2 the default console host is Windows Terminal ([Microsoft's support page](https://support.microsoft.com/en-us/windows/apps/command-prompt-and-windows-powershell)). The black box is not the default state; it is the fallback.

## First, whose black box is this

conhost is not simply "the old terminal". It is the system's fallback host: every time a process is created without a console, `kernelbase.dll` starts one alongside to catch it. Seeing a black box does not mean conhost is broken, only that the delegation did not hand off.

Two ways to tell:

```text
$env:WT_SESSION    -> did this process start inside a WT tab
Window class name  -> CASCADIA_HOSTING_WINDOW_CLASS, or ConsoleWindowClass
```

`WT_SESSION` is injected by Windows Terminal into child processes and is empty in a plain conhost window. It only says "this process started inside WT", not that WT is the system default terminal — two different things.

The window class needs one P/Invoke. If that is too much, open Task Manager: when delegation works, `WindowsTerminal.exe` has `OpenConsole.exe` under it, and the client under that.

Stop judging by "is `cmd.exe`'s parent conhost". conhost is attached from the side and is not the parent of the client; as measured, `cmd.exe`'s parent is the shell that launched it.

## The default terminal is a two-stage delegation, not a swapped exe

The Microsoft terminal repo's [spec #492](https://github.com/microsoft/terminal/blob/main/doc/specs/%23492%20-%20Default%20Terminal/spec.md) splits this into three processes:

- inbox console: `C:\Windows\System32\conhost.exe`, shipped with the system, always present;
- updated console: `OpenConsole.exe`, shipping with the Windows Terminal package;
- terminal UX: `WindowsTerminal.exe`, the actual UI.

The flow when a console is created: the process has no console → `kernelbase.dll` starts a conhost → conhost looks at the connect packet to see whether a window is wanted → if so, it checks whether a "stand-in console" is registered, and hands off if there is one → the stand-in console then checks whether a "terminal application" is registered, and hands off again. After that the UI is drawn by Windows Terminal with ConPTY underneath.

![The two-stage handoff: conhost looks up DelegationConsole and hands to the stand-in console; OpenConsole then looks up DelegationTerminal and hands to the terminal UI; if either stage fails the handoff stops there and the window stays a black box](assets/fig1_delegation.png)

The conhost that handed off does not exit. The spec says why: signals like Ctrl+C have to be forwarded to the client through it, and the OS only knows the one originally attached. So it stays in the process tree, at the bottom of the chain.

The spec also has the line that explains the silence:

> If any portion of the delegation fails, we will progressively degrade back to a `conhost` style Win32+GDI UX and nothing will be different from before.

If any stage fails, everything degrades back to conhost, indistinguishable from before. No log, no event, nothing in Event Viewer — falling back is a normal path by design.

## `%%Startup` is not an arbitrary name

Delegation is registered under `HKCU\Console\%%Startup`, two `REG_SZ` values:

```text
DelegationConsole    {2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}
DelegationTerminal   {E12CFF52-A866-4C77-9A90-F570A7AA2C6B}
```

The values are COM class CLSIDs, not exe paths. The spec explains the choice: packaged apps, classic apps and WinRT libraries can all register COM servers, while conhost sits outside any package and can only look up the class root by CLSID.

The `%%` has an explanation too. Subkeys under `HKCU\Console` are traditionally named after the client path — this machine has `%SystemRoot%_System32_WindowsPowerShell_v1.0_powershell.exe`, one console preference set per exe. `%%` will never resolve to a valid path, which makes it the right place for two values that belong to no exe.

The spec adds that the subkey was created separately to prepare for adding ACL protection to these two values later. If a script cannot change them, check permissions first.

You do not need to memorise the two GUIDs, and must not mistype a digit. They are written in the Windows Terminal package's own `AppxManifest.xml`, as two `<com:Class Id="...">` entries.

`OpenConsole.exe` and `WindowsTerminal.exe` live in the same package and version together; upgrading WT replaces the stand-in console as well.

## Check all three places

Delegation needs three things at once; break any one and you get the black box:

| Part | How to check | What good looks like |
| --- | --- | --- |
| Package registration | `Get-AppxPackage -Name *WindowsTerminal*` | `Status = Ok`, `SignatureKind = Store` |
| Execution alias | `$env:LOCALAPPDATA\Microsoft\WindowsApps\wt.exe` | exists, 0 bytes, attributes include `ReparsePoint` |
| Delegation values | two values under `HKCU:\Console\%%Startup` | both GUIDs present |

The 0-byte alias makes people think the file is corrupt. An AppExecutionAlias is a 0-byte reparse point pointing at the real exe in the package; when it breaks it does not shrink, it disappears.

On this machine, when it broke, the package status was still `Ok`; what was missing were the alias and the two values. "The package works" and "`wt` is not found" can hold at the same time.

## What half-broken looks like

The three parts fail independently, all with the same symptom. Work out which one before touching anything:

| What is broken | Symptom | First move |
| --- | --- | --- |
| Package not registered | `Get-AppxPackage` finds nothing, or `Status` is not `Ok` | reinstall from the Store |
| Alias gone | `wt` is not recognized, yet package status is `Ok` | re-register the package |
| Values gone | `wt` opens windows, new consoles are still conhost | restore the two GUIDs |

This machine had the last two at once. Restore only the alias and `wt` opens but the default terminal stays conhost; restore only the values and the setting can be chosen but the command line still goes nowhere.

## Fix

Restore the alias first. Take `InstallLocation` from the package, do not copy a version number by hand:

```powershell
$pkg = Get-AppxPackage -Name Microsoft.WindowsTerminal
Add-AppxPackage -Register (Join-Path $pkg.InstallLocation 'AppxManifest.xml') -DisableDevelopmentMode
```

This re-registers the package for the current user, and the alias and COM classes come back together. Then write the two values:

```powershell
$k = 'HKCU:\Console\%%Startup'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty -Path $k -Name DelegationConsole  -Value '{2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}'
Set-ItemProperty -Path $k -Name DelegationTerminal -Value '{E12CFF52-A866-4C77-9A90-F570A7AA2C6B}'
```

The settings UI has the same switch: Windows Terminal settings → Startup → Default terminal application, choose Windows Terminal, and it writes these two values.

The change does not affect windows already open. Delegation happens at the moment a console is created, and afterwards the host that took over owns the session; changing the registry cannot migrate it, so open a new window.

No restart, no cache clearing: delegation is looked up every time a console is created, and the next window follows the new values.

## A related quirk: `powershell` resolves in two places as well

On the same machine, typing `powershell` in Win+R and in a terminal lands on two different exes.

Win+R goes through ShellExecute, which reads `HKCU\Software\Microsoft\Windows\CurrentVersion\App Paths\powershell.exe`; on this machine its default value is `C:\Program Files\PowerShell\7\pwsh.exe`. A terminal goes through PATH, where `powershell.exe` exists only in `C:\Windows\System32\WindowsPowerShell\v1.0` — 5.1.

That value can be changed by hand: point the default at 7's `pwsh.exe` and Win+R lands on 7. It only affects the ShellExecute path — Win+R, shortcuts, taskbar jumps — not `powershell` typed at a prompt.

PATH's first entry is `C:\Program Files\PowerShell\7`, but that directory contains only `pwsh.exe`, not `powershell.exe`. So "7 is first on PATH" and "typing `powershell` still runs 5.1" both hold.

To change App Paths, note that the key `Get-Item` returns is read-only and `SetValue` reports `Cannot write`. Open a writable handle:

```powershell
$k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey(
    'Software\Microsoft\Windows\CurrentVersion\App Paths\powershell.exe', $true)
$k.SetValue('', 'C:\Program Files\PowerShell\7\pwsh.exe')
$k.Close()
```

## One command to verify

```powershell
# Which console host does a new window get, and is delegation registered?
"wt alias:"
Get-Command wt.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
"package:"
Get-AppxPackage -Name *WindowsTerminal* | Select-Object Name, Version, Status
"startup key:"
Get-ItemProperty 'HKCU:\Console\%%Startup' -ErrorAction SilentlyContinue |
    Select-Object DelegationConsole, DelegationTerminal
"this console:"
"WT_SESSION=$env:WT_SESSION"
Add-Type -Namespace W -Name N -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n);
'@
$sb = New-Object System.Text.StringBuilder 256
[void][W.N]::GetClassName([W.N]::GetConsoleWindow(), $sb, 256)
"class=$sb"
```

The "this console" lines have to run in a **newly opened** window. An old window keeps the host it started with; fixing things will not change it.

Of the four outputs only these two lines describe the current window; the other three are configuration state. If configuration is all right and this one still says `ConsoleWindowClass`, the window was probably open before the change.

To judge whether the default terminal took effect, look at `WT_SESSION` and the window class, not at how the window looks — a black box can be recoloured and resized, the class name cannot.

## Two things often confused for one

Whether `wt` works, and whether the default terminal is WT, are two things. The first is package registration and the alias; the second is the delegation values. `wt` opening windows while new terminals are still black boxes means only the second half is missing.
