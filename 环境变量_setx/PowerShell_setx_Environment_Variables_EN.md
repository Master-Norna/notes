# setx reports success, but the current window cannot see it: the environment block is a snapshot taken at process startup

Run `setx MY_VAR hello` in a terminal, and this is the line that comes back (measured on a Chinese-language system):

```
成功: 指定的值已得到保存。
```

That line reads "Success: the specified value has been saved." Now check the current process's environment variables with `Get-ChildItem Env:` — MY_VAR is not in the list. setx did not lie: the value really was written, into the registry; but `Get-ChildItem Env:` reads the current process's own environment block, that block of memory was copied at the moment the process was created, and setx does not touch any already-running process.

The one-sentence answer: **the environment block is a snapshot taken at process start; setx only writes the registry**. The fix is direct too: open a new terminal window and it is there; if you need it in the current window as well, add one line with `$env:MY_VAR = 'hello'`, or read it from the registry and write it into the current process.

The machine is Windows 11 26H2 (build 26300.10251), Windows PowerShell 5.1.26100.10248 and PowerShell 7.6.11. Every output below was run once in each of the two shells; except for the variable-name suffix, the items match one by one. The probe is [probe-env.ps1](probe-env.ps1) in this directory; change the name with `-Tag` to rerun it.

## Three ledgers

Environment variables are stored in three layers, and the writers and readers differ per layer:

| Layer | Where it lives | Who can write | Who can read |
| --- | --- | --- | --- |
| Machine | `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | `setx /M`, requires admin | new processes of every user |
| User | `HKCU\Environment` | `setx`, the .NET API, system properties | new processes of that user |
| Process | memory, one block per process | the process itself: `$env:`, the .NET Process layer | itself and the child processes it spawns |

The probe's variable is called `YAN_PROBE_SETX_51`; here is the 5.1 run:

```
Shell: 5.1.26100.10248 (Desktop)
Var: YAN_PROBE_SETX_51
Before            Machine=[] User=[] Process=[] Env-Drive=[False]
AfterApiSet       Machine=[] User=[from-api] Process=[] Env-Drive=[False]
  child cmd.exe sees: [%YAN_PROBE_SETX_51%]
  child python os.environ: ABSENT
  setx said:  成功: 指定的值已得到保存。 (exit=0)
AfterSetx         Machine=[] User=[from-setx] Process=[] Env-Drive=[False]
  registry: YAN_PROBE_SETX_51 REG_SZ from-setx
  child cmd.exe sees: [%YAN_PROBE_SETX_51%]
AfterProcessFix   Machine=[] User=[from-setx] Process=[from-setx] Env-Drive=[True]
  child cmd.exe sees: [from-setx]
AfterCleanup      Machine=[] User=[] Process=[from-setx] Env-Drive=[True]
  registry clean: yes
```

Read it line by line. First the .NET API writes the value into the User layer: the registry now has `from-api`, while the current process's `Process` and the `Env:` drive are both empty; the two child processes started along the way cannot see it either — cmd prints `[%YAN_PROBE_SETX_51%]` verbatim, because its environment block also lacks the variable and the percent-sign reference is treated as ordinary characters; python's `os.environ` shows ABSENT. Now write with setx instead: the User layer becomes `from-setx`, and the current process and child processes still see nothing. The `registry:` line is what `reg query HKCU\Environment` reads back: setx writes the `REG_SZ` type.

The last two lines are the fix and the cleanup. The fix: write the User layer's value into the current process's Process layer, `Env-Drive` turns True at once, and the same cmd child immediately prints `[from-setx]` — a child process always sees its parent's block; this line is the most direct evidence in the piece. The cleanup: after the registry is deleted back to empty, the current process's Process layer still holds `from-setx` and `Env-Drive` is still True — the process block does not change when the registry entry is deleted; the three ledgers each go their own way.

![Environment variables in three layers and the process tree: setx writes into the User layer of the registry, where the value lives; the current window's environment block is a snapshot from startup and does not contain it; child processes inherit the old snapshot and lack it too; after writing the registry value into the Process layer, the current window and its children see it at once; a terminal newly started from explorer takes a fresh snapshot and sees it](assets/fig1_three_layers.png)

## setx only writes the registry

The [setx documentation](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx) puts it beyond doubt:

> This command writes variables to the master environment in the registry. Variables set with setx variables are available in future command windows only, not in the current command window.

It writes into the master environment in the registry; variables set with setx take effect only in future command windows, not in the current command window. Everything in this piece grows out of that one sentence.

Two side notes. One is `/M`: with it, setx writes the machine-level Environment (under HKLM), requires administrator rights, and affects all users; the experiments in this piece are all at the user level. The other is the 1024-character limit, written on the same page of the docs — feed it 1100 characters and setx truncates and still reports success:

```
警告: 正保存的数据被裁断到 1024 字符。 成功: 指定的值已得到保存。
```

That line reads "Warning: the data being saved was truncated to 1024 characters." and then "Success: the specified value has been saved." Read it back from the registry and the length is exactly 1024 ([probe-regtype.ps1](probe-regtype.ps1), identical in both shells). Truncation does not change the exit code; it stays 0. The docs also warn that if truncated text overwrites an existing variable, the original data may be lost. For variables holding long paths or long lists, this is a trap.

## The stored values have more than one type

`reg query HKCU\Environment /v NAME` shows the type. Store once with each of the four forms; both shells give the same result:

| How it is written | Registry type | What gets stored |
| --- | --- | --- |
| `setx NAME plain-value` | `REG_SZ` | `plain-value` |
| `setx NAME '%COMSPEC%\probe'` | `REG_EXPAND_SZ` | `%COMSPEC%\probe`, reference kept as-is |
| `[Environment]::SetEnvironmentVariable('NAME','%COMSPEC%\probe','User')` | `REG_SZ` | `%COMSPEC%\probe` |
| `setx NAME '~COMSPEC~\probe'` | `REG_SZ` | `~COMSPEC~\probe` |

Three places are worth stopping at. First, setx does not expand `%COMSPEC%`; it stores `REG_EXPAND_SZ` with the reference kept as-is. The [registry value types documentation](https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-value-types) defines `REG_EXPAND_SZ` as "contains unexpanded environment variable references, for example %PATH%". Read this variable back through the .NET API's User layer and you get the expanded `C:\WINDOWS\system32\cmd.exe\probe` — the API expands on read. Second, the same value written through the .NET API stores as `REG_SZ`; read it back through the User layer and it is still the literal `%COMSPEC%\probe`. `REG_SZ` is not among the types that expand, so the reference is a dead literal and what you read is always the percent signs themselves. The same pair of percent signs, two write paths, two types. Third, the `~VAR~` escape from the docs — the claim is that tildes turn into percent signs and it is stored as `%VAR%` — did not reproduce on this machine: `~COMSPEC~\probe` was stored verbatim, tildes and all, as type `REG_SZ`.

## Why a new window works but a new tab in the old window does not

A newly opened terminal window is a newly created process, and its snapshot takes the latest values from the registry; the setx docs' own words are available in future command windows only. One mechanism has documentation to stand on: [WM_SETTINGCHANGE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange). After a setting like an environment variable changes, this message should be broadcast with lParam set to "Environment" (the docs' words: To effect a change in the environment variables for the system or the user, broadcast this message with lParam set to the string "Environment"), and a process receiving the message should re-read the settings it uses. Whether this chain works on your machine needs no guessing: open a new terminal window, run `Get-ChildItem Env:` once, and one line gives the answer.

The reverse also fails: a new tab in the old window. The shell process a new tab launches still has that terminal process opened in the morning as its parent — its block is the snapshot taken at startup, and the child inherits that same old copy. The probe's cmd child printing the literal `[%YAN_PROBE_SETX_51%]` is the same story; opening a new tab in Windows Terminal or starting another cmd inside an old PowerShell window both belong to this class.

## Three fixes for the current window

| Fix | Which ledger it touches | Boundary |
| --- | --- | --- |
| open a new terminal window | touches no ledger; the new process takes a new snapshot | the old window still cannot see it; the current window's scene (directory, history, background jobs) stays in the old window |
| `$env:MY_VAR = 'hello'` | the Process layer of the current process | valid only for the current window and the processes it spawns from now on; gone when the window closes; does not write the registry |
| read from the registry and write into Process | same as above, value taken from the registry | for when you want the registry's value rather than typing it again |

The third one is the line the probe measured:

```powershell
[Environment]::SetEnvironmentVariable(
    'YAN_PROBE_SETX_51',
    [Environment]::GetEnvironmentVariable('YAN_PROBE_SETX_51', 'User'),
    'Process')
```

After the write, `Env-Drive=[True]` and the child process sees it immediately. `$env:MY_VAR = 'hello'` writes the same layer; only the value comes from the keyboard. To make the variable stick, the order is: first `setx` (or the .NET API) writes the registry, then `$env:` patches the current session — none of the three fixes above writes the registry back, and `$env:` changes do not touch the registry either; the two ledgers are modified separately. The thorough way is to log off and back in, rebuilding the whole session's environment; for one variable that is usually not worth it.

## Check which ledger holds it first

`reg query HKCU\Environment /v NAME` checks the registry ledger; `Get-ChildItem Env:NAME` checks the current process's ledger. If the former has it and the latter does not, setx did not fail — this window was simply born before the variable existed. Open a new terminal, or patch one line with `$env:`, and the two ledgers agree.