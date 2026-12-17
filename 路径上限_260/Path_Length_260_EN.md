# The Windows path limit of 260 characters: the file is right there, yet Python says No such file or directory

A file written through the `\\?\` prefix, read moments later with a plain path: Python raises `FileNotFoundError [Errno 2] No such file or directory` — the file is on disk, written successfully seconds ago. cmd says "The system cannot find the path specified", .NET says "Could not find a part of the path", and not one of them says **the path is too long**. This is Windows' `MAX_PATH` limit at work: a path is capped at 260 characters by default, and that 260 includes the terminating null, so only 259 are actually usable. On this machine (`LongPathsEnabled=0`) this article measures the boundary (259 passes, 260 fails), then has six entry points touch the same over-length path to see who errors, who errors honestly, and who can get around it.

## Push a path past 260 first

The construction does not depend on the machine: under `%TEMP%`, build a 60-level directory tree through the `\\?\` prefix and write one file at the bottom — that path is longer than 260 characters (the exact length depends on how long your `%TEMP%` path is; the script prints `DEEPFILE_LEN` when it finishes — as long as it is past 260, it hits the same wall). `\\?\` is Win32's long-path prefix; with it you can write depths a plain path cannot (details in the next section). Then touch it with plain paths, and first nail the boundary down — put two files in the same tree whose full paths are exactly 259 and exactly 260 characters:

```python
# Two files whose full paths are exactly 259 and 260 chars, both written via \\?\
for target in (259, 260):
    n = target - len(b) - 1          # b is the directory they live in
    with open("\\\\?\\" + os.path.join(b, "x" * n), "w") as f:
        f.write("ok")
# Then open each one with a plain path (no prefix)
```

Opening with plain paths: **259 characters succeeds, 260 characters fails** (`FileNotFoundError`). One character apart, one reads and the other does not. This is no coincidence — `MAX_PATH` is defined as 260 including the invisible terminating null, so the path string itself holds at most 259 characters. [Microsoft's documentation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation) states the structure plainly: "drive letter, colon, backslash, name components separated by backslashes, and a terminating null character", and its example is "D:\ followed by a 256-character path string + <NUL>". The docs also give the most common way people hit it: "you may hit this limitation if you are cloning a git repo that has long file names into a folder that itself has a long name" — cloning a repo with long filenames into a folder whose own name is long.

## The same over-length path, six entry points, six results

Take that over-length file that does exist and have six entry points touch it (on this machine `LongPathsEnabled=0`; Python 3.12 ships a longPathAware manifest and is still stopped by the limit — manifest and registry must both be in place for it to take effect; see the next section):

| Tool | Plain path | Error text | With `\\?\` prefix |
| --- | --- | --- | --- |
| Python 3.12 `open()` | ✗ | `FileNotFoundError [Errno 2] No such file or directory` | ✓ reads the content |
| .NET (PS 5.1) `File.ReadAllText` | ✗ | `Could not find a part of the path` | ✓ reads the content |
| cmd `dir` | ✗ | `The system cannot find the path specified.` | — (cmd does not take the prefix) |
| PowerShell 5.1 `Remove-Item -Recurse` | ✗ | `Could not find a part of the path` | ✓ deletes successfully |
| node v22 `fs.readFileSync` | ✓ reads the content | — | — |
| git `clone` into a deep directory | ✗ | `fatal: could not create leading directories …: Filename too long` | — (git does not take the prefix) |

A few points worth stopping at. First, **not one of the first four tools says "the path is too long"**: Python says the file does not exist, .NET and PowerShell say "could not find a part of the path", cmd says "cannot find the path specified". The file is there — it was written through `\\?\` seconds ago and can be read back through `\\?\` — so every one of these "can't find"s is the path length sounding the alarm, in the misleading word "not found". node is the exception on this machine: it reads the same over-length path without complaint. Same machine, same path, different answers from different tools — do not extrapolate one tool's behavior to another. Second, **git is the only one that tells the truth**: `Filename too long`, immediately obvious as a length problem, exit code 128. Third, the `\\?\` prefix is not a master key: Python, .NET and PowerShell honor it; cmd and git do not.

## Where 260 comes from, and what `\\?\` is

`MAX_PATH = 260` is the old ceiling of the Win32 file APIs, null terminator included. Microsoft left two exits.

![One hurdle in path length: plain paths from 0 to 259 characters read fine — MAX_PATH=260 includes the terminating null, so the path string itself stops at 259; past 260 lies the over-length zone where plain paths report only "not found", never "too long". In that zone two exits lead to about 32,767 characters: exit A is the long-path prefix \\?\ (python / .NET / PowerShell honor it; cmd / git do not); exit B is registry LongPathsEnabled=1 plus a longPathAware manifest (the system-level route — both conditions must hold at once).](assets/fig1_path_axis.png)

The first exit is the `\\?\` prefix: when a path starts with it, the API hands the rest of the string to the system with minimal conversion, and the ceiling rises from 260 to about 32,767 characters. The price is stricter rules — absolute paths only, no forward slashes `/` as separators, no `.` or `..`, and relative paths remain under `MAX_PATH` all the same. The UNC counterpart is written `\\?\UNC\server\share`. The prefix itself is not part of the path; it only tells the system to stop normalizing.

The second exit is the per-application long-path switch, and **both conditions must hold at once**: `LongPathsEnabled` (REG_DWORD) set to 1 under `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem`, **and** a `longPathAware` element in the application's manifest. This machine's registry value is 0, so even though Python 3.6+ declared longPathAware years ago, plain paths still hit the wall. The registry switch also works through Group Policy: Computer Configuration → Administrative Templates → System → Filesystem → "Enable Win32 long paths". The docs warn that the value is cached per process and may need a restart to take effect globally, and that "the shell and the file system have different requirements" — a path the APIs can create may not be accepted by the Explorer UI.

## The git corner: the config does not save you

git's behavior in deep directories deserves its own section, because "turn on `core.longpaths`" is the most common folk remedy online, and on this machine it does not work. With the default configuration, `git clone` into a target inside a deep directory reports `Filename too long` and exits 128 — it cannot even create the directories, but at least it fails legibly. With `core.longpaths=true` turned on (tried both with `-c` and with a temporary `GIT_CONFIG_GLOBAL`), the object-download phase passes (it prints `done.`), but the checkout phase throws `fatal: this operation must be run in a work tree`, followed by `warning: Clone succeeded, but checkout failed`, the exit code is still 128, and not one file lands in the working tree. Control experiment: with the same `core.longpaths=true`, cloning into a short-path directory exits 0 with every file present — so the configuration itself is not broken; the failure is what happens when it meets a deep path (measured here with git 2.55.0.windows.3 and registry 0; other versions may differ). The conclusion: do not treat `core.longpaths` as the cure for deep paths. To clone into a deep directory, shorten the path first, or turn on the registry switch.

## What to do

From the cheapest upward:

- **Shorten the path** — the once-and-for-all fix. Move the project to a shallow root (say `D:\p` instead of a long user directory plus layer after layer of nested folders). `node_modules` is the most common victim: npm's deep nesting plus long package names blows past 260 easily.
- **The `\\?\` prefix** — fine for file-by-file operations in a script (read, write and delete all verified), but remember: absolute paths only, no `.`/`..`, and tools like cmd and git do not take it.
- **Turn on the registry switch** (`LongPathsEnabled=1`, or the Group Policy route) — the system-level, proper exit, but every application must declare longPathAware itself: Python 3.6+ and modern .NET do; older tools may not. Changing the registry needs admin rights; this article's machine was left at 0, and the effect of turning it on follows Microsoft's documentation.
- **git in deep directories**: shorten the path first; `core.longpaths` did not save the checkout in this article's environment.

## The rule

"No such file or directory" does not always mean the file is gone — on Windows it more often means the path went past the 259-character hurdle, and most tools report only "not found", never "too long". The next time you meet such a "not found", count the characters first, then go looking for the file.

---

Environment and reproduction: Windows build 26300.10251, PowerShell 5.1.26100.10248, Python 3.12.14, node v22.23.3, git 2.55.0.windows.3; `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled = 0`. The probe script `probe-maxpath.ps1` sits next to this file (builds the deep tree, nails the boundary, runs the tool matrix; writes and deletes only under `%TEMP%`, no admin needed); its header carries the run commands for both shells.