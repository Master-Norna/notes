# Two lines from `where python`, three from `py -0p`, five paths from `uv python list`: Python on Windows has four entry points

The same `python`, four entry points, four interpreters.

`where python` returns two lines, the first under `E:\聊天记录\.yan\环境\py\Scripts`, the second under `D:\Program Files`. `py -0p` returns three, the top one reading "Active venv" with the star next to it. `uv python list` has five lines with local paths, four versions, 3.10 through 3.13.

None of the three commands is wrong; they read four different ledgers. PATH honours order, the launcher honours environment variables and the registry, uv honours only its own directory.

Of the four entry points, only `python` is a literal "you type what it finds"; the other three look interpreters up in their own books. When one lands wrong it does not report an error — you get an import failure inside a Python that never had the package.

## `python` hits the first match on PATH

`Get-Command python` gives the first entry on PATH: `E:\聊天记录\.yan\环境\py\Scripts\python.exe`. This machine's PATH has 40 entries, that one is third; `D:\Program Files` is eighteenth. Whoever comes first wins, regardless of version.

`where.exe` lists both lines, the second being `D:\Program Files\python.exe`. Run both commands and you know which one is hit first and what is lined up behind it. Run only `Get-Command`, and the second Python never appears.

`pip` follows the same rule. `Get-Command pip` lands on `…\环境\py\Scripts\pip.exe`, the same directory as `python.exe`, so `pip install` installs into the venv, not into the 3.11 under `D:\Program Files`.

## That third `python.exe` is a venv entry point

```text
> python -c "import sys; print(sys.prefix); print(sys.base_prefix)"
E:\聊天记录\.yan\环境\py
E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
```

Two different values mean a virtual environment is running. `prefix` is the venv itself, `base_prefix` is the full interpreter it borrows; the standard library and the interpreter body live in the latter, while the venv directory holds only shells like `Scripts` and `Lib\site-packages`, with no `Lib\os.py`.

`sys.executable` may also be the entry program inside the venv rather than the real thing. To know which CPython is running, read `base_prefix`.

## The hinge is `home` in `pyvenv.cfg`

The `python.exe` inside a venv is an entry point: on start it follows `home` in `pyvenv.cfg` to find the interpreter and the standard library. This machine has two cfg files pointing at two entirely different places.

The main environment, `E:\聊天记录\.yan\环境\py`:

```ini
home = E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
implementation = CPython
uv = 0.12.18
version_info = 3.12
include-system-site-packages = false
seed = true
```

Tianlai's `E:\项目\天籁\.venv`:

```ini
home = D:\Program Files
include-system-site-packages = false
version = 3.11.6
executable = D:\Program Files\python.exe
command = D:\Program Files\python.exe -m venv E:\项目\天籁\.venv
```

The second one settles something easy to misread: `D:\Program Files\python.exe` (3.11.6) is not "one more Python installed on this machine" — it is the base of another venv. `home` is an absolute path; delete that directory and Tianlai's venv can no longer find its interpreter. By the same token, the main 3.12 is not the one inside `E:\聊天记录\.yan\环境\py` but the one under `...\python\cpython-3.12-windows-x86_64-none`.

A venv directory can be rebuilt at will; the base that `home` names cannot be moved.

## What gets installed, and who can see it

The three entry points have three separate `site-packages`:

- `python -m pip install` installs into `E:\聊天记录\.yan\环境\py\Lib\site-packages`;
- `py -3.11 -m pip install` installs into `D:\Program Files\Lib\site-packages`;
- `uv pip install` looks for a `.venv` in the current directory, or `VIRTUAL_ENV`, and errors out asking you to run `uv venv` if neither exists.

A package is importable only by the interpreter it was installed under. A package visible in `pip list` disappears from another entry point — the environment is not broken, the two Pythons never shared a library directory.

## `py` is another program, not an alias

`C:\WINDOWS\py.exe`, version 3.11.6150.1013 as `Get-Command py` reports it. The launcher is a separate program that can start any registered version on the machine, but it does not read PATH.

Its rules, in order:

1. If `VIRTUAL_ENV` is set, use that venv;
2. Otherwise, use the highest version registered in the registry.

Remove `VIRTUAL_ENV` and run again, the two states side by side:

| | `py -0p` | `py -c "import sys; print(sys.version.split()[0])"` |
| --- | --- | --- |
| with `VIRTUAL_ENV` | first line `*` + "Active venv" → `…\环境\py\Scripts\python.exe`, then 3.13, 3.11 | 3.12.14 |
| without `VIRTUAL_ENV` | the 3.13 line carries the `*`, the first line disappears | 3.13.14 |

The `*` in `py -0p` marks **the one that would be used now, not the highest version**. When it marks the active venv, it does not even show a version number, but four words.

The rules come from the [Python Launcher for Windows](https://docs.python.org/3/using/windows.html#launcher) section of the Python docs, which also lists the `PY_PYTHON` environment variable as another layer; nobody sets it here, so the behaviour is the two rules above.

## The registry lists only two versions

`HKCU\Software\Python\PythonCore` has only `3.11` and `3.13`; the machine-level `HKLM\SOFTWARE\Python\PythonCore` is empty. Hence:

```text
> py -3.12 -c "print(1)"
No suitable Python runtime found
Pass --list (-0) to see all detected environments on your machine
```

3.12 is on this machine, is the main interpreter, and the launcher says it is not there. **Its "installed versions" table contains nothing uv installed**: the table comes from the registry, with two optional `py.ini` files able to override it, neither present here; uv does not write to any of these when installing an interpreter.

`py -3.11` does start, landing on `D:\Program Files\python.exe`, 3.11.6, `tags/v3.11.6:8b6ee5b` — the base of Tianlai's venv from the previous section.

## uv is the fourth ledger

`uv python dir` returns `E:\聊天记录\.yan\环境\python`, a directory of its own, unrelated to PATH or the registry.

`uv python list`, the five lines with local paths:

```text
cpython-3.13.15-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.13-windows-x86_64-none\python.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\bin\python3.12.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none\python.exe
cpython-3.11.16-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.11-windows-x86_64-none\python.exe
cpython-3.10.21-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.10-windows-x86_64-none\python.exe
```

Five paths, four versions. 3.12 appears twice: `环境\bin\python3.12.exe` is a uv shim (47,104 bytes), `环境\python\cpython-3.12-...\python.exe` is the real thing. `环境\bin` is second on PATH, ahead of the venv, so typing `python3.12` hits the shim while `python` hits the venv in third place.

A uv-created venv leaves one extra line `uv = 0.12.18` in `pyvenv.cfg`; Tianlai's cfg has no such line.

Keep two commands apart: `uv python install 3.13` puts an interpreter into `uv python dir`, `uv venv` uses it to make a venv. After the former, `py` shows no reaction at all; the latter's environments also have `home` pointing under `uv python dir`.

## Four entry points in one table

| You type | Who resolves it | Basis | Where it lands here |
| --- | --- | --- | --- |
| `python` | the command interpreter | PATH order | `…\环境\py\Scripts\python.exe`, 3.12.14 in the venv |
| `py` | `C:\WINDOWS\py.exe` | `VIRTUAL_ENV`, else highest in the registry | 3.12.14 / 3.13.14 |
| `py -3.11` | same | exact version in the registry | `D:\Program Files\python.exe`, 3.11.6 |
| `python3.12` | the command interpreter | second PATH entry | uv's shim, pointing at 3.12.14 |
| `uv python` | uv | its own install directory | 3.10.21 / 3.11.16 / 3.12.14 / 3.13.15 |

## A one-command check

Save the following as a `.ps1` and run it; ASCII only, so both 5.1 and 7 can read it:

```powershell
# Which Python does each entry point resolve to?
# ASCII only: Windows PowerShell 5.1 decodes BOM-less files as ANSI.
"where python:"
where.exe python 2>$null
""
"py -0p:"
py -0p 2>$null
""
"uv python dir:"
uv python dir 2>$null
""
"current python:"
python -c "import sys; print(sys.executable); print(sys.version.split()[0]); print('prefix', sys.prefix); print('base  ', sys.base_prefix)"
```

Then check three things:

- Is the first line of `where python` the `sys.executable` that `python -c` printed?
- Are `sys.prefix` and `sys.base_prefix` equal — a difference means a venv;
- Does `py -0p` list the version you just installed? If not, revisit the registry section.

## The same version number can exist twice

The 3.11 in `py -0p` is 3.11.6 under `D:\Program Files`; uv's directory holds a `cpython-3.11.16` as well. Same first two numbers, different patch, different path, different packages. Search paths for `3.11` and you get two hits; search for `3.11.6` and only one.

This is also why `py -3.11` and `uv run --python 3.11` can land on different interpreters: the former consults the registry, the latter uv's directory.

## Pin the version

uv honours `.python-version` in the project directory, one line such as `3.12`. `uv run` inside the project picks the interpreter by it, creating a `.venv` first if absent. This is project-level; change directory and it no longer applies.

For scripts uv does not manage, write the interpreter's full path. Failing that, plain `python` is steadier than `py`: PATH is fixed on a machine, while `py` follows `VIRTUAL_ENV`.

## Three ways they fail to line up

Install 3.12 and `py -3.12` says it is missing — uv's versions never reach the registry, and this is not a broken install. To use it, write the absolute path, or use `uv run`.

A script says `py` — most CI images have no launcher, so the same script runs 3.12 locally and dies with `py: command not found` in the pipeline. On one machine, whether `VIRTUAL_ENV` is set also gives it two different versions.

`where python` returns two lines — if the first one is broken it does not fall back to the second; you get the first one's error, the second is only a shadow. To know whether the second works, run its absolute path.

`python -V` answers the version; `sys.executable` answers who is running; `sys.base_prefix` answers what it stands on. Read all three and the four ledgers line up.
