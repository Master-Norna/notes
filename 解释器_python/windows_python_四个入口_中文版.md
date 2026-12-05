# `where python` 两个，`py -0p` 三行，`uv python list` 五条路径：Windows 上的 Python 分四个入口

同一个 `python`，四个入口指向四份解释器。

`where python` 回两行，第一行在 `E:\聊天记录\.yan\环境\py\Scripts`，第二行在 `D:\Program Files`。`py -0p` 回三行，头一行写着「Active venv」，星号挂在那儿。`uv python list` 里带本机路径的有五行，四个版本，从 3.10 到 3.13。

三条命令都没错，它们看的是四本不同的账：PATH 认顺序，launcher 认环境变量和注册表，uv 只认自己的目录。

四个入口里，只有 `python` 是「你敲什么它找什么」的直译，另外三个都按各自的账本找解释器。找错的时候不报错，只会在一个没装包的 Python 里 import 失败。

## `python` 命中 PATH 里的第一个

`Get-Command python` 给出 PATH 里的第一个：`E:\聊天记录\.yan\环境\py\Scripts\python.exe`。这台机器的 PATH 有 40 项，它排第 3；`D:\Program Files` 排第 18。谁排前面谁赢，跟版本新旧无关。

`where.exe` 把两行都列出来，第二行是 `D:\Program Files\python.exe`。两个命令都跑一遍，才知道先命中的是谁、后面还排着谁。只跑 `Get-Command`，第二行那个 Python 从来不会出现。

`pip` 也是同一套规则。`Get-Command pip` 落在 `…\环境\py\Scripts\pip.exe`，和 `python.exe` 同目录，于是 `pip install` 装进的是 venv，不是 `D:\Program Files` 那份 3.11。

## 第 3 项那个 python.exe 是 venv 的入口

```text
> python -c "import sys; print(sys.prefix); print(sys.base_prefix)"
E:\聊天记录\.yan\环境\py
E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none
```

两个值不一样，说明正在跑的是一个虚拟环境。`prefix` 是 venv 自己，`base_prefix` 是它借用的完整解释器；标准库和解释器本体都在后者目录里，venv 目录里只有 `Scripts`、`Lib\site-packages` 这些壳，没有 `Lib\os.py`。

`sys.executable` 也可能是 venv 里那个入口程序，而不是真身。要确认跑的是哪一份 CPython，看 `base_prefix`。

## 命门是 `pyvenv.cfg` 的 `home`

venv 里那个 `python.exe` 是个入口，启动后按 `pyvenv.cfg` 的 `home` 去找解释器与标准库。这台机器上有两份 cfg，指向两个完全不同的地方。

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

第二份说明了一件容易看错的事：`D:\Program Files\python.exe`（3.11.6）在这台机器上不是「多装的一份 Python」，它是另一个 venv 的地基。`home` 记的是绝对路径，删掉那个目录，天籁的 venv 就找不到解释器。同理，主力的 3.12 也不是 `E:\聊天记录\.yan\环境\py` 里那份，而是 `...\python\cpython-3.12-windows-x86_64-none` 里那份。

venv 目录可以随便重建，`home` 指的那份 base 不能动。

## 装到哪，谁看得见

三个入口各有各的 `site-packages`：

- `python -m pip install` 装进 `E:\聊天记录\.yan\环境\py\Lib\site-packages`；
- `py -3.11 -m pip install` 装进 `D:\Program Files\Lib\site-packages`；
- `uv pip install` 找当前目录的 `.venv`，或者环境里的 `VIRTUAL_ENV`，两个都没有就报错，让你先 `uv venv`。

装在哪份解释器下，就只有那份 import 得到。`pip list` 里看见的包，换一个入口就消失，这不是环境坏了，是两个 Python 从来不共用一个库目录。

## `py` 是另一个程序，不是别名

`C:\WINDOWS\py.exe`，`Get-Command py` 报的版本是 3.11.6150.1013。launcher 是单独的一个程序，能启动机器上任何登记过的版本，但它不读 PATH。

它的规则有两条，按顺序：

1. 环境里有 `VIRTUAL_ENV`，就用那个 venv；
2. 没有，就用注册表里登记的最高版本。

把 `VIRTUAL_ENV` 从环境里去掉再跑一次，两态对照：

| | `py -0p` | `py -c "import sys; print(sys.version.split()[0])"` |
| --- | --- | --- |
| 有 `VIRTUAL_ENV` | 头一行 `*` + 「Active venv」→ `…\环境\py\Scripts\python.exe`，后面 3.13、3.11 | 3.12.14 |
| 去掉 `VIRTUAL_ENV` | 3.13 那一行带 `*`，头一行整个消失 | 3.13.14 |

`py -0p` 那个 `*` 标的是**现在会用的那个，不是版本号最高的那个**。它标在 Active venv 上的时候，写的还不是版本号，是四个字。

规则出自 Python 文档的 [Python Launcher for Windows](https://docs.python.org/3/using/windows.html#launcher) 一节。文档里还列了 `PY_PYTHON` 环境变量这一层，那一条平时没人设，看到的行为就是上面两条。

## 注册表里只登记了两个版本

`HKCU\Software\Python\PythonCore` 下只有 `3.11` 和 `3.13` 两项，机器级那份 `HKLM\SOFTWARE\Python\PythonCore` 是空的。于是：

```text
> py -3.12 -c "print(1)"
No suitable Python runtime found
Pass --list (-0) to see all detected environments on your machine
```

3.12 就在这台机器上，正在当主力，launcher 说没有。**它那张「已安装版本」表里没有 uv 装的任何一份**：表来自注册表，另有两个 `py.ini` 可以覆盖，本机都没有；uv 装解释器时不往这些地方写。

`py -3.11` 能起来，落到 `D:\Program Files\python.exe`，3.11.6，`tags/v3.11.6:8b6ee5b`——就是上一节里天籁 venv 的 base。

## uv 是第四本账

`uv python dir` 回 `E:\聊天记录\.yan\环境\python`，一个自己的目录，和 PATH、注册表都不相干。

`uv python list` 里带本机路径的五条：

```text
cpython-3.13.15-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.13-windows-x86_64-none\python.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\bin\python3.12.exe
cpython-3.12.14-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.12-windows-x86_64-none\python.exe
cpython-3.11.16-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.11-windows-x86_64-none\python.exe
cpython-3.10.21-windows-x86_64-none    E:\聊天记录\.yan\环境\python\cpython-3.10-windows-x86_64-none\python.exe
```

五个路径、四个版本。3.12 出现两次：`环境\bin\python3.12.exe` 是 uv 的 shim（47,104 字节），`环境\python\cpython-3.12-...\python.exe` 是真身。`环境\bin` 在 PATH 第 2 项，比 venv 还靠前，所以敲 `python3.12` 命中的是 shim，`python` 反而命中了第 3 项的 venv。

uv 建的 venv 会在 `pyvenv.cfg` 里多留一行 `uv = 0.12.18`，天籁那份 cfg 里没有这一行。

两件工具不要混：`uv python install 3.13` 往 `uv python dir` 里放解释器，`uv venv` 用它造 venv。前者装完，`py` 那边不会有任何反应；后者造出来的环境，`home` 也指在 `uv python dir` 下面。

## 四个入口一张表

| 敲什么 | 谁在解析 | 依据 | 这台机器落到 |
| --- | --- | --- | --- |
| `python` | 命令解释器 | PATH 顺序 | `…\环境\py\Scripts\python.exe`，venv 里的 3.12.14 |
| `py` | `C:\WINDOWS\py.exe` | `VIRTUAL_ENV`，没有则注册表最高版 | 3.12.14 / 3.13.14 |
| `py -3.11` | 同上 | 注册表里的精确版本 | `D:\Program Files\python.exe`，3.11.6 |
| `python3.12` | 命令解释器 | PATH 第 2 项 | uv 的 shim，指向 3.12.14 |
| `uv python` | uv | 自己的安装目录 | 3.10.21 / 3.11.16 / 3.12.14 / 3.13.15 |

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
```

跑完对着看三件事：

- `where python` 的第一行是不是 `python -c` 报的 `sys.executable`；
- `sys.prefix` 与 `sys.base_prefix` 是否相同，不同就是 venv；
- `py -0p` 里有没有你刚装的那个版本，没有就去查注册表那一节。

## 同一个版本号也可能有两份

`py -0p` 里那份 3.11 是 3.11.6，在 `D:\Program Files`；uv 目录里还有一份 `cpython-3.11.16`。前两位一样，补丁号不同，路径不同，装的包也不同。按 `3.11` 搜路径会搜出两个结果，按 `3.11.6` 才是唯一的那一个。

这也是 `py -3.11` 与 `uv run --python 3.11` 可能落到不同解释器的原因：前者查注册表，后者查 uv 目录。

## 钉住版本

uv 认项目目录下的 `.python-version`，里面一行字，比如 `3.12`。`uv run` 进项目按它挑解释器，没有 `.venv` 就先造一个。这条是项目级的，换个目录就不生效。

不归 uv 管的脚本，解释器写全路径。退一步写 `python` 也比 `py` 稳：PATH 在一台机器上是固定的，`py` 会跟着 `VIRTUAL_ENV` 变。

## 三种对不上的场合

装完 3.12，`py -3.12` 说没有——uv 装的版本不进注册表，这不算装坏。要用它就写绝对路径，或者用 `uv run`。

脚本里写了 `py`——多数 CI 镜像里没有 launcher，同一个脚本在本地跑 3.12、在流水线上 `py: command not found`。同一台机器上有没有 `VIRTUAL_ENV`，它也会给两个版本。

`where python` 有两行——第一行那份坏了不会自动落到第二行，报的是第一行的错，第二行只是个影子。要确认第二行能不能用，得单独跑它的绝对路径。

`python -V` 回答版本；`sys.executable` 回答谁在跑；`sys.base_prefix` 回答它靠谁站着。三个一起看，四本账才对得上。
