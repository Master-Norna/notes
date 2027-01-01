# Two lines from `where python`, three from `py -0p`, five paths from `uv python list`: six interpreters on this Windows, four entry points

The same `python`, four entry points, each keeping its own books.

`where python` returns two lines, the first under `E:\聊天记录\.yan\环境\py\Scripts`, the second under `D:\Program Files`. `py -0p` returns three, the top one carrying a star. `uv python list` has five lines with local paths, four versions, 3.10 through 3.13.

Together the three commands list six interpreters: 3.10.21, 3.11.6, 3.11.16, 3.12.14, 3.13.14, 3.13.15. Two are 3.11, two are 3.13, differing in the patch number. On top of that, the main venv and Tianlai's venv are both in use, each with a `python.exe` of its own.

None of the three commands is wrong; they do not read the same ledger. PATH has one, the launcher has one (environment variables plus the registry), uv has one, and a venv has one more in `pyvenv.cfg`. All four together are what Python looks like on this machine.

Of the four entry points, `python` and `python3.12` are literal translations of PATH (you type a name, it finds the first match), while `py` and uv look interpreters up in their own books. When one lands wrong it does not report an error, you get an import failure inside a Python that never had the package. Installing wrong is the same story: `pip install` goes into the main venv, and `py -3.11` sees none of it.

## `python` hits the first match on PATH

`Get-Command python` gives the first entry on PATH: `E:\聊天记录\.yan\环境\py\Scripts\python.exe`. This machine's PATH has 40 entries; `…\环境\py\Scripts` is third, `D:\Program Files\` is eighteenth. Whoever comes first wins, regardless of version.

`where.exe` lists both lines, the second being `D:\Program Files\python.exe`. Run both commands and you know which one is hit first and what is lined up behind it. Run only `Get-Command`, and the second Python never appears.

The order is not a claim, it can be flipped:

```text
> $env:PATH = "D:\Program Files;" + $env:PATH
> where.exe python
D:\Program Files\python.exe
E:\聊天记录\.yan\环境\py\Scripts\python.exe
> python -c "import sys; print(sys.version.split()[0], sys.executable)"
3.11.6 D:\Program Files\python.exe
```

Move that entry to the front and the two lines swap; `python` becomes 3.11.6 at once. Only `$env:PATH` in this process changed, the system environment variable did not, and a new window is back to 3.12.14.

`pip` follows the same rule: the first line of `where.exe pip` is `…\环境\py\Scripts\pip.exe`, the same directory as `python.exe`; `pip -V` reports `from E:\聊天记录\.yan\环境\py\Lib\site-packages\pip (python 3.12)`. The second line, `D:\Program Files\Scripts\pip.exe`, only gets a turn when the first one is broken.

## That `python.exe` in the venv is just a shell

```text
> python -c "import sys; print(sys.prefix); print(sys.base_prefix)"
E:\聊天记录\.yan\环境\py
E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
```

Two different values mean a virtual environment is running. `prefix` is the venv itself, `base_prefix` is the full interpreter it borrows.

The top level of a venv holds `Scripts`, `Lib`, `pyvenv.cfg` and the like, with no interpreter body. Ask `Test-Path` for two things and the venv has neither: no `Lib\os.py`, no `python312.dll`; point it at the base directory and both are True. The standard library and the runtime DLL live over there in the base; the `python.exe` in the venv gets nothing but a path.

There are two kinds of shell, one per tool that made it. The main one was made by uv: `Scripts\python.exe` is 47,104 bytes, `环境\bin\python3.12.exe` is also 47,104 bytes, and the two files share a SHA-256: the same program. Tianlai's was made by `python -m venv`: `Scripts\python.exe` is 270,616 bytes, a different shell, more than five times the size.

`sys.executable` reports the shell, not the real thing. To know which CPython is running, read `base_prefix`.

## The hinge is `home` in `pyvenv.cfg`

The `python.exe` inside a venv follows `home` in `pyvenv.cfg` on start to find the interpreter and the standard library. This machine has two cfg files pointing at two entirely different places.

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

The second one settles something easy to misread: `D:\Program Files\python.exe` (3.11.6) is not "one more Python installed on this machine"; it is the base of another venv. `home` records an absolute path, and the venv directory has neither `python311.dll` nor `Lib\os.py`, so the dependency is hard: the venv directory can be rebuilt at will, the base that `home` names cannot be moved.

By the same token, the main 3.12 is not the one inside `E:\聊天记录\.yan\环境\py` but the one under `…\python\cpython-3.12-windows-x86_64-none`. The venv is a shell; the base is the interpreter.

## `py` is another program and does not read PATH

`C:\WINDOWS\py.exe`, version 3.11.6150.1013 as `Get-Command py` reports it. The launcher is a separate program that can start any registered version on the machine, but it does not consult PATH.

The evidence is the second line of `py -0p`: 3.13 lives in `E:\python\Moonshell\.python-build\python-3.13.14\python.exe`, a directory that is not among the 40 PATH entries, so `where.exe python` will never list it.

Its rules come in three layers, in order:

1. If `VIRTUAL_ENV` is set, use that venv;
2. Otherwise, read `PY_PYTHON` and look that up in its table;
3. Failing both, use the highest version registered in the registry.

Four states measured:

| Environment | First line of `py -0p` | `py -c "import sys; print(sys.version.split()[0])"` |
| --- | --- | --- |
| with `VIRTUAL_ENV` | the `*` is on `…\环境\py\Scripts\python.exe` | 3.12.14 |
| with `VIRTUAL_ENV`, plus `PY_PYTHON=3.11` | same, the `*` does not move | 3.12.14 |
| no `VIRTUAL_ENV`, `PY_PYTHON=3.11` | the 3.11 line carries the `*` | 3.11.6 |
| neither | the 3.13 line carries the `*` | 3.13.14 |

The second row deserves a note: `VIRTUAL_ENV` beats `PY_PYTHON`. With a venv active and `PY_PYTHON` set at the same time, `py` still uses the venv.

`py -0` and `py -0p` are two columns of one table: on the starred row, `-0` writes four words, "Active venv", and `-0p` writes the path; `py --list-paths` prints the same as `py -0p`. The three-layer order matches the measurements, and the rules come from the [Python Launcher for Windows](https://docs.python.org/3/using/windows.html#launcher) section of the Python docs.

## The registry lists only two versions

`HKCU\Software\Python\PythonCore` has only `3.11` and `3.13`; the machine-level `HKLM\SOFTWARE\Python\PythonCore` is empty; neither `C:\Windows\py.ini` nor `%LOCALAPPDATA%\py.ini` exists. Hence:

```text
> py -3.12 -c "print(1)"
No suitable Python runtime found
Pass --list (-0) to see all detected environments on your machine
or set environment variable PYLAUNCHER_ALLOW_INSTALL to use winget
or open the Microsoft Store to the requested version.
```

3.12 is on this machine, is the main interpreter, and the launcher says it is not there. Its "installed versions" table comes from the registry, and not one version uv installed is in it; `PY_PYTHON=3.12` returns the same four lines; `PY_PYTHON` only picks from that table, and with no 3.12 in the table there is nothing to pick.

The table holds two minors while the machine has six interpreters, because one minor can exist twice: 3.11.6 under `D:\Program Files`, 3.11.16 in the uv directory; 3.13.14 under `E:\python\Moonshell`, 3.13.15 in the uv directory. So `py -3.11` and `uv python find 3.11` land on two different 3.11s, with different version strings: the former `3.11.6 (tags/v3.11.6:8b6ee5b, …) [MSC v.1935]`, the latter `3.11.16 (main, …) [MSC v.1944]`. Searching paths for `3.11` gives two hits; only `3.11.6` is unique.

## uv keeps its own books

`uv python dir` returns `E:\聊天记录\.yan\环境\python`, a directory of its own, unrelated to PATH or the registry.

The five lines of `uv python list` with local paths:

```text
cpython-3.13.15-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.13-windows-x86_64-none\python.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\bin\python3.12.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none\python.exe
cpython-3.11.16-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.11-windows-x86_64-none\python.exe
cpython-3.10.21-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.10-windows-x86_64-none\python.exe
```

Five paths, four versions. 3.12 appears twice: `环境\bin\python3.12.exe` is a uv shim, `环境\python\cpython-3.12-...\python.exe` is the real thing. `环境\bin` is second on PATH, ahead of the venv, so typing `python3.12` hits the shim while `python` hits the venv in third place.

The shim only passes the buck: `python3.12 -c "import sys; print(sys.executable)"` reports the real thing, `…\cpython-3.12-windows-x86_64-none\python.exe`, with `prefix` equal to `base_prefix`; it creates no venv, it just runs that complete 3.12.

A uv-created venv leaves one extra line in `pyvenv.cfg`, `uv = 0.12.18`; Tianlai's cfg has no such line, but does have `executable` and `command`.

Keep two commands apart: `uv python install 3.13` puts an interpreter into `uv python dir`, and `uv venv` uses it to make a venv. After the former, `py` shows no reaction at all; the environments the latter creates also have `home` pointing under `uv python dir`.

## Four entry points in one table

| You type | Who resolves it | Basis | Where it lands here |
| --- | --- | --- | --- |
| `python` | the command interpreter | PATH order | `…\环境\py\Scripts\python.exe`, 3.12.14 in the venv |
| `py` | `C:\WINDOWS\py.exe` | `VIRTUAL_ENV`, else `PY_PYTHON`, else the highest in the registry | 3.12.14 / 3.13.14 |
| `py -3.11` | same | the exact version in the registry | `D:\Program Files\python.exe`, 3.11.6 |
| `python3.12` | the command interpreter | second PATH entry | uv's shim, handing over to 3.12.14 |
| `uv python` | uv | its own install directory | 3.10.21 / 3.11.16 / 3.12.14 / 3.13.15 |

The same `python -c` run through different entry points, four identity fields:

| Entry point | Version | `sys.executable` | `prefix` | `base_prefix` |
| --- | --- | --- | --- | --- |
| `python` | 3.12.14 | `…\环境\py\Scripts\python.exe` | `…\环境\py` | `…\cpython-3.12-…` |
| `py` (with `VIRTUAL_ENV`) | 3.12.14 | same | same | same |
| `py` (no `VIRTUAL_ENV`) | 3.13.14 | `E:\python\Moonshell\…\python.exe` | = `sys.executable` | = `sys.executable` |
| `python3.12` | 3.12.14 | `…\cpython-3.12-…\python.exe` | = `sys.executable` | = `sys.executable` |
| `py -3.11` | 3.11.6 | `D:\Program Files\python.exe` | `D:\Program Files` | `D:\Program Files` |

## One package, imported through four entry points

The four ledgers come down to one thing in the end: which library an `import` reaches. Three packages queried through four entry points, `importlib.util.find_spec` returning None meaning it is not on `sys.path`:

| Package | `python` (3.12.14 venv) | `py -3.11` (3.11.6) | uv 3.11.16 | uv 3.13.15 |
| --- | --- | --- | --- | --- |
| `markdown` | `…\环境\py\Lib\site-packages` | none | none | none |
| `requests` | `…\环境\py\Lib\site-packages` | none | none | none |
| `numpy` | `…\环境\py\Lib\site-packages` | `%APPDATA%\Python\Python311\site-packages` | same directory | none |

`markdown` and `requests` are installed only in the main venv; change entry point and they are gone. The environment is not broken: the two Pythons never shared a library directory.

The `numpy` row hides a fifth library directory. 3.11.6 has no numpy in its own `D:\Program Files\Lib\site-packages`; it found it in the user site, `C:\Users\25734\AppData\Roaming\Python\Python311\site-packages`. That directory is split by minor (`Python311`, `Python312`, `Python313`), and every 3.11 on the machine shares one copy: uv's 3.11.16 cannot see `requests` yet sees the same numpy, because the two land on the same user site.

A venv switches the user site off: `site.ENABLE_USER_SITE` is False for both the main 3.12 and Tianlai's 3.11. Tianlai's numpy sits in its own `Lib\site-packages`, two files of the same version 2.4.6 as the user-site copy, independent of each other.

So "installed yet not importable" has only two causes: it went into another entry point's `Lib\site-packages`, or it went into the user site while what runs is a venv.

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
""
"user site:"
python -c "import site; print(site.ENABLE_USER_SITE); print(site.getusersitepackages())"
```

Then check three things:

- Is the first line of `where python` the `sys.executable` that `python -c` printed?
- Are `sys.prefix` and `sys.base_prefix` equal (a difference means a venv);
- Does `py -0p` list the version you just installed? If not, revisit the registry section.

All three matching means the four entry points keep one ledger; one mismatching means the package went into a copy you are not looking at.

## Pin the version

uv honours `.python-version` in the project directory, one line such as `3.12`. `uv run` inside the project picks the interpreter by it, creating a `.venv` first if absent. This is project-level; change directory and it no longer applies.

For scripts uv does not manage, write the interpreter's full path. Failing that, plain `python` is steadier than `py`: PATH is fixed on a machine, while `py` follows `VIRTUAL_ENV`.

## Three ways they fail to line up

Install 3.12 and `py -3.12` says it is missing: versions uv installs never reach the registry, and this is not a broken install. To use it, write the absolute path, or use `uv run`.

A script says `py`: most CI images have no launcher, so the same script runs 3.12 locally and dies with `py: command not found` in the pipeline. On one machine, whether `VIRTUAL_ENV` is set also gives it two different versions.

`where python` returns two lines: if the first one is broken it does not fall back to the second; you get the first one's error, the second is only a shadow. To know whether the second works, run its absolute path.

`python -V` answers the version; `sys.executable` answers who is running; `sys.base_prefix` answers what it stands on. Read all three and the four ledgers line up.
