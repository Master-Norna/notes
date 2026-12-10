# `where python` 两行，`py -0p` 三行，`uv python list` 五条：这台 Windows 上六份解释器，四个入口

同一个 `python`，四个入口各查各的账。

`where python` 回两行，第一行在 `E:\聊天记录\.yan\环境\py\Scripts`，第二行在 `D:\Program Files`。`py -0p` 回三行，头一行带星号。`uv python list` 里带本机路径的有五行，四个版本，从 3.10 到 3.13。

三条命令合起来列出六份解释器：3.10.21、3.11.6、3.11.16、3.12.14、3.13.14、3.13.15。六份里两份 3.11、两份 3.13，补丁号不同。另外主力和天籁两个 venv 也在用，它们各自也带一个 `python.exe`。

三条命令都没错，它们查的不是同一本账：PATH 一本，launcher 一本（环境变量加注册表），uv 一本，venv 还有一本 `pyvenv.cfg`。四本账合起来，才是这台机器上 Python 的全貌。

四个入口里，`python` 与 `python3.12` 是「敲什么找什么」的 PATH 直译，`py` 和 uv 按各自的账本找解释器。找错的时候不报错，只会在一个没装包的 Python 里 import 失败；装错也一样，`pip install` 进了主力 venv，`py -3.11` 那边一行都看不见。

## `python` 命中 PATH 里的第一个

`Get-Command python` 给出 PATH 里的第一个：`E:\聊天记录\.yan\环境\py\Scripts\python.exe`。这台机器的 PATH 有 40 项，`…\环境\py\Scripts` 排第 3，`D:\Program Files\` 排第 18。谁排前面谁赢，跟版本新旧无关。

`where.exe` 把两行都列出来，第二行是 `D:\Program Files\python.exe`。两个命令都跑一遍，才知道先命中的是谁、后面还排着谁。只跑 `Get-Command`，第二行那个 Python 从来不会出现。

顺序不是说法，是能翻的：

```text
> $env:PATH = "D:\Program Files;" + $env:PATH
> where.exe python
D:\Program Files\python.exe
E:\聊天记录\.yan\环境\py\Scripts\python.exe
> python -c "import sys; print(sys.version.split()[0], sys.executable)"
3.11.6 D:\Program Files\python.exe
```

把那一项提到最前，两行对调，`python` 立刻变成 3.11.6。改的只是这个进程里的 `$env:PATH`，系统环境变量没动，新开一个窗口又是 3.12.14。

`pip` 也是同一套规则：`where.exe pip` 第一行 `…\环境\py\Scripts\pip.exe`，与 `python.exe` 同目录；`pip -V` 报 `from E:\聊天记录\.yan\环境\py\Lib\site-packages\pip (python 3.12)`。第二行 `D:\Program Files\Scripts\pip.exe` 只在第一行失效时才轮得到。

## venv 那个 python.exe 只是壳

```text
> python -c "import sys; print(sys.prefix); print(sys.base_prefix)"
E:\聊天记录\.yan\环境\py
E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
```

两个值不一样，说明正在跑的是一个虚拟环境。`prefix` 是 venv 自己，`base_prefix` 是它借用的完整解释器。

venv 目录顶层是 `Scripts`、`Lib`、`pyvenv.cfg` 这一类东西，没有解释器本体。`Test-Path` 问两样，venv 里都没有：`Lib\os.py` 没有，`python312.dll` 也没有；换成 base 目录，两样都是 True。标准库和运行时的 DLL 都在 base 那边，venv 这个 `python.exe` 拿到的只是一条路。

壳有两种，按造它的工具分。主力这份是 uv 造的，`Scripts\python.exe` 47,104 字节；`环境\bin\python3.12.exe` 也是 47,104 字节，两个文件 SHA-256 相同，是同一个程序。天籁那份是 `python -m venv` 造的，`Scripts\python.exe` 270,616 字节，另一套壳，字节数差五倍多。

`sys.executable` 报的是壳，不是真身。要确认跑的是哪一份 CPython，看 `base_prefix`。

## 命门是 `pyvenv.cfg` 的 `home`

venv 里那个 `python.exe` 启动后按 `pyvenv.cfg` 的 `home` 去找解释器与标准库。这台机器上有两份 cfg，指向两个完全不同的地方。

主力环境 `E:\聊天记录\.yan\环境\py`：

```ini
home = E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
implementation = CPython
uv = 0.12.18
version_info = 3.12
include-system-site-packages = false
seed = true
```

天籁的 `E:\项目\天籁\.venv`：

```ini
home = D:\Program Files
include-system-site-packages = false
version = 3.11.6
executable = D:\Program Files\python.exe
command = D:\Program Files\python.exe -m venv E:\项目\天籁\.venv
```

第二份说明了一件容易看错的事：`D:\Program Files\python.exe`（3.11.6）在这台机器上不是「多装的一份 Python」，它是另一个 venv 的地基。`home` 记的是绝对路径，venv 目录里又没有 `python311.dll` 和 `Lib\os.py`，这层依赖是硬的——venv 目录随手能重建，`home` 指的那份 base 不能挪。

同理，主力的 3.12 也不是 `E:\聊天记录\.yan\环境\py` 里那份，而是 `…\python\cpython-3.12-windows-x86_64-none` 里那份。venv 是壳，base 才是解释器。

## `py` 是另一个程序，不读 PATH

`C:\WINDOWS\py.exe`，`Get-Command py` 报的版本是 3.11.6150.1013。launcher 是单独的一个程序，能启动机器上任何登记过的版本，但它不查 PATH。

证据在 `py -0p` 的第二行：3.13 落在 `E:\python\Moonshell\.python-build\python-3.13.14\python.exe`，这个目录不在 PATH 的 40 项里，`where.exe python` 永远不会列出它。

它的规则有三层，按顺序：

1. 环境里有 `VIRTUAL_ENV`，就用那个 venv；
2. 没有，看 `PY_PYTHON`，按它去表里找；
3. 再没有，用注册表里登记的最高版本。

四态实测：

| 环境 | `py -0p` 头一行 | `py -c "import sys; print(sys.version.split()[0])"` |
| --- | --- | --- |
| 有 `VIRTUAL_ENV` | `*` 在 `…\环境\py\Scripts\python.exe` | 3.12.14 |
| 有 `VIRTUAL_ENV`，另设 `PY_PYTHON=3.11` | 同上，`*` 不动 | 3.12.14 |
| 无 `VIRTUAL_ENV`，`PY_PYTHON=3.11` | 3.11 那一行带 `*` | 3.11.6 |
| 都没有 | 3.13 那一行带 `*` | 3.13.14 |

表里第二行值得单说：`VIRTUAL_ENV` 压过 `PY_PYTHON`。环境里既开着 venv 又写了 `PY_PYTHON`，`py` 还是用 venv。

`py -0` 与 `py -0p` 是同一张表的两列：星号行在 `-0` 里写四个字「Active venv」，在 `-0p` 里写路径；`py --list-paths` 与 `py -0p` 输出一样。三层的顺序与实测对得上，规则出自 [Python Launcher for Windows](https://docs.python.org/3/using/windows.html#launcher) 一节。

## 注册表里只登记了两个版本

`HKCU\Software\Python\PythonCore` 下只有 `3.11` 和 `3.13` 两项，机器级那份 `HKLM\SOFTWARE\Python\PythonCore` 是空的；`C:\Windows\py.ini` 与 `%LOCALAPPDATA%\py.ini` 也都不存在。于是：

```text
> py -3.12 -c "print(1)"
No suitable Python runtime found
Pass --list (-0) to see all detected environments on your machine
or set environment variable PYLAUNCHER_ALLOW_INSTALL to use winget
or open the Microsoft Store to the requested version.
```

3.12 就在这台机器上，正在当主力，launcher 说没有。它那张「已安装版本」表来自注册表，uv 装的那几份一份都不在里面；`PY_PYTHON=3.12` 回同样四行——`PY_PYTHON` 只是在这张表里挑，表里没有 3.12 就是没有。

表里只有两个 minor，机器上却有六份解释器，因为同一个 minor 可以有两份：3.11.6 在 `D:\Program Files`，3.11.16 在 uv 目录；3.13.14 在 `E:\python\Moonshell`，3.13.15 在 uv 目录。于是 `py -3.11` 与 `uv python find 3.11` 落到两个不同的 3.11，版本串也不同：前者 `3.11.6 (tags/v3.11.6:8b6ee5b, …) [MSC v.1935]`，后者 `3.11.16 (main, …) [MSC v.1944]`。按 `3.11` 搜路径能搜出两个结果，按 `3.11.6` 才是唯一的那一个。

## uv 自己一本账

`uv python dir` 回 `E:\聊天记录\.yan\环境\python`，一个自己的目录，和 PATH、注册表都不相干。

`uv python list` 里带本机路径的五条：

```text
cpython-3.13.15-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.13-windows-x86_64-none\python.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\bin\python3.12.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none\python.exe
cpython-3.11.16-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.11-windows-x86_64-none\python.exe
cpython-3.10.21-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.10-windows-x86_64-none\python.exe
```

五个路径、四个版本。3.12 出现两次：`环境\bin\python3.12.exe` 是 uv 的 shim，`环境\python\cpython-3.12-...\python.exe` 是真身。`环境\bin` 在 PATH 第 2 项，比 venv 还靠前，所以敲 `python3.12` 命中的是 shim，`python` 反而命中了第 3 项的 venv。

shim 只负责转手：`python3.12 -c "import sys; print(sys.executable)"` 报的是真身 `…\cpython-3.12-windows-x86_64-none\python.exe`，`prefix` 与 `base_prefix` 相等——它不造 venv，直接把那一份完整的 3.12 跑起来。

uv 建的 venv 会在 `pyvenv.cfg` 里多留一行 `uv = 0.12.18`；天籁那份 cfg 里没有这一行，多的是 `executable` 与 `command`。

两件工具不要混：`uv python install 3.13` 往 `uv python dir` 里放解释器，`uv venv` 用它造 venv。前者装完，`py` 那边不会有任何反应；后者造出来的环境，`home` 也指在 `uv python dir` 下面。

## 四个入口一张表

| 敲什么 | 谁在解析 | 依据 | 这台机器落到 |
| --- | --- | --- | --- |
| `python` | 命令解释器 | PATH 顺序 | `…\环境\py\Scripts\python.exe`，venv 里的 3.12.14 |
| `py` | `C:\WINDOWS\py.exe` | `VIRTUAL_ENV`，没有则 `PY_PYTHON`，再没有则注册表最高版 | 3.12.14 / 3.13.14 |
| `py -3.11` | 同上 | 注册表里的精确版本 | `D:\Program Files\python.exe`，3.11.6 |
| `python3.12` | 命令解释器 | PATH 第 2 项 | uv 的 shim，转手给 3.12.14 |
| `uv python` | uv | 自己的安装目录 | 3.10.21 / 3.11.16 / 3.12.14 / 3.13.15 |

同一个 `python -c` 换个入口跑，四个身份字段：

| 入口 | 版本 | `sys.executable` | `prefix` | `base_prefix` |
| --- | --- | --- | --- | --- |
| `python` | 3.12.14 | `…\环境\py\Scripts\python.exe` | `…\环境\py` | `…\cpython-3.12-…` |
| `py`（有 `VIRTUAL_ENV`） | 3.12.14 | 同上 | 同上 | 同上 |
| `py`（无 `VIRTUAL_ENV`） | 3.13.14 | `E:\python\Moonshell\…\python.exe` | = `sys.executable` | = `sys.executable` |
| `python3.12` | 3.12.14 | `…\cpython-3.12-…\python.exe` | = `sys.executable` | = `sys.executable` |
| `py -3.11` | 3.11.6 | `D:\Program Files\python.exe` | `D:\Program Files` | `D:\Program Files` |

## 同一个包，四个入口各 import 一次

四本账最后落到一件事上：`import` 到的是哪份库。拿三个包在四个入口里各查一次，`importlib.util.find_spec` 回 None 就是不在 `sys.path` 里：

| 包 | `python`（3.12.14 venv） | `py -3.11`（3.11.6） | uv 3.11.16 | uv 3.13.15 |
| --- | --- | --- | --- | --- |
| `markdown` | `…\环境\py\Lib\site-packages` | — | — | — |
| `requests` | `…\环境\py\Lib\site-packages` | — | — | — |
| `numpy` | `…\环境\py\Lib\site-packages` | `%APPDATA%\Python\Python311\site-packages` | 同一个目录 | — |

`markdown` 与 `requests` 只装在主力 venv 里，换个入口就没了。这不是环境坏了：两个 Python 从来不共用一个库目录。

`numpy` 那一行藏着第五个库目录。3.11.6 自己那份 `D:\Program Files\Lib\site-packages` 里没有 numpy，它是在 user site 里找到的：`C:\Users\25734\AppData\Roaming\Python\Python311\site-packages`。这个目录按 minor 分（`Python311`、`Python312`、`Python313`），同一台机器上所有 3.11 共用一份——uv 那份 3.11.16 看不到 `requests`，却看得到同一个 numpy，就是因为它俩落在同一个 user site 上。

venv 会把 user site 关掉：主力 3.12 与天籁 3.11 的 `site.ENABLE_USER_SITE` 都是 False。天籁那份 numpy 在它自己的 `Lib\site-packages` 里，与 user site 那份是两份文件、同一个版本 2.4.6，互不影响。

于是「装了却 import 不到」只有两种成因：装进了另一个入口的 `Lib\site-packages`，或者装进了 user site、而当前跑的是 venv。

## 一条命令自查

下面这段存成 `.ps1` 直接跑，只用 ASCII 字符，5.1 和 7 都能读：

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

跑完对着看三件事：

- `where python` 的第一行是不是 `python -c` 报的 `sys.executable`；
- `sys.prefix` 与 `sys.base_prefix` 是否相同，不同就是 venv；
- `py -0p` 里有没有你刚装的那个版本，没有就去查注册表那一节。

三条都对上，四个入口就是同一本账；有一条对不上，包就装在你没在看的那一份里。

## 钉住版本

uv 认项目目录下的 `.python-version`，里面一行字，比如 `3.12`。`uv run` 进项目按它挑解释器，没有 `.venv` 就先造一个。这条是项目级的，换个目录就不生效。

不归 uv 管的脚本，解释器写全路径。退一步写 `python` 也比 `py` 稳：PATH 在一台机器上是固定的，`py` 会跟着 `VIRTUAL_ENV` 变。

## 三种对不上的场合

装完 3.12，`py -3.12` 说没有——uv 装的版本不进注册表，这不算装坏。要用它就写绝对路径，或者用 `uv run`。

脚本里写了 `py`——多数 CI 镜像里没有 launcher，同一个脚本在本地跑 3.12、在流水线上 `py: command not found`。同一台机器上有没有 `VIRTUAL_ENV`，它也会给两个版本。

`where python` 有两行——第一行那份坏了不会自动落到第二行，报的是第一行的错，第二行只是个影子。要确认第二行能不能用，得单独跑它的绝对路径。

`python -V` 回答版本；`sys.executable` 回答谁在跑；`sys.base_prefix` 回答它靠谁站着。三个一起看，四本账才对得上。
