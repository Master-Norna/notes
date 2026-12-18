# Compress-Archive on 5.1: zip entry separators are backslashes — Windows extracts them fine, Linux yields file names with a literal `\`

A zip packed on Windows, sent to Linux and extracted: what comes out is not a directory tree but a pile of files whose names contain `\`: `sub\a.txt` becomes a single file with a backslash in its name, instead of `a.txt` inside the `sub/` directory. The transfer did not corrupt it, and the extraction tool is not at fault — the package itself is: Windows PowerShell 5.1's Compress-Archive writes entry separators as `\`, while the ZIP specification uses `/`. Windows tools swallow `\` as a separator, so extraction on Windows looks normal; Linux unzip, Python's zipfile, and most cross-platform tools treat `\` as an ordinary character, and the directory tree is lost.

Measured here (5.1.26100.10248 and 7.6.11; on the Linux side, WSL Ubuntu 22.04 with Python 3.10.12): a package built by 5.1 has entries like `sub\a.txt`, and Linux extracts two file names with literal backslashes; a package built by 7 has entries like `sub/a.txt`, and both sides form the tree normally. In other words, the same packing command, only the PowerShell version changed — the produced zip meets a different fate on Linux.

## Reproduce it first

The probes are [probe-carch.ps1](probe-carch.ps1) (build a directory tree in each shell → pack → list entries), [probe-wsl-zip.py](probe-wsl-zip.py) (list entries and extract on the Linux side), [probe-expand.ps1](probe-expand.ps1) (Expand-Archive round-trip on the Windows side), and [probe-zip-extra.ps1](probe-zip-extra.ps1) (tar entry listing + Expand-Archive symmetry in both shells).

Listing the entries of 5.1's Compress-Archive output:

```text
ENTRY=[sub\a.txt] backslash=True
ENTRY=[sub\nested\b.txt] backslash=True
```

The same command under 7:

```text
ENTRY=[sub/a.txt] backslash=False
ENTRY=[sub/nested/b.txt] backslash=False
```

And what Python's zipfile sees in WSL when extracting the 5.1 package:

```text
namelist: ['sub\\a.txt', 'sub\\nested\\b.txt']
ON-DISK: /sub\a.txt
ON-DISK: /sub\nested\b.txt
```

The namelist literally holds backslashes; extractall puts two files with a literal `\` in their names on disk — the `sub/` and `nested/` directories simply do not exist. Extracting the 7 package gives the normal `sub/a.txt`, `sub/nested/b.txt` tree.

## The ZIP specification uses forward slashes

In the ZIP format (PKWARE's .ZIP File Specification, APPNOTE), entry paths use the forward slash `/` as the separator — the spec is unambiguous about it. The reason is straightforward too: an entry name is a block of bytes meant to travel across platforms, and the forward slash is the one separator recognized by tools on UNIX, Windows, and macOS alike; the backslash is the private business of Windows file systems, and other systems do not treat it as a separator. An archive format designed to flow across systems, if it used one vendor's private separator, would have that separator treated as an ordinary character wherever it landed. Tools implemented to the spec — Info-ZIP's unzip, Python's zipfile, most extractors on Linux/macOS — parse paths by `/` and treat `\` as part of the file name.

Windows PowerShell 5.1's Compress-Archive does not do this: it writes entries with the system path separator `\`. This was reported as non-compliant (MicrosoftDocs/PowerShell-Docs [#4975](https://github.com/MicrosoftDocs/PowerShell-Docs/issues/4975), "Compress-Archive path separator does not follow standard", 2019-10). PowerShell 7 rewrote the compression pipeline; its entries use `/`, compliant.

## Why Windows is fine and Linux explodes

The defect is on the write side; the tolerance is on the extract side — two things to keep apart.

On the write side, only 5.1's Compress-Archive is non-compliant (writes `\`); 7, after the rewrite, writes `/`. On the extract side it is the reverse — nearly every tool on Windows treats `\` as a separator, so the non-compliant entries it packed get digested by its own family. Measured: Expand-Archive in both shells extracting the same 5.1 package both recover the full directory tree:

```text
# Expand-Archive in 5.1 and in 7, extracting the 5.1 package, both put on disk:
\sub
\sub\nested
\sub\a.txt
\sub\nested\b.txt
```

`sub\nested\b.txt` is a file in a real directory tree (`sub/` → `nested/` → `b.txt`), not a single file with a backslash in its name. That is why the problem is not found during development: packing and extracting on the same Windows machine, everything works, no matter which shell you use — the tolerance comes from the Windows/.NET extraction layer, not from Compress-Archive.

Once the package leaves Windows, the rules change. Linux unzip and Python's zipfile parse entry names by the spec's `/`; `\` is just an ordinary character — `sub\a.txt` becomes a file whose name contains a backslash, not `a.txt` inside `sub/`. The directory tree is lost entirely, and every place in your scripts that looks for the file by `sub/a.txt` comes up empty.

![The entry names written by 5.1 and by 7 differ by one separator byte: sub\a.txt versus sub/a.txt. The same 5.1 package sent to two extraction sites: on Windows, Expand-Archive treats \ as a separator and the directory tree is fully recovered; on Linux, unzip and zipfile treat \ as an ordinary character and extract two flat files whose names contain backslashes — the sub/ directory does not exist.](assets/fig1_two_fates.png)

There is one more place that lies to you: `tar.exe -tf` listing the 5.1 package shows entries as `sub/a.txt`, `sub/nested/b.txt` — compliant-looking. That is bsdtar treating `\` as a separator on read and normalizing it to forward slashes for display; the bytes stored in the package are still `\`. Do not use `tar -tf` as the compliance check; go by the namelist read by zipfile on the Linux side.

Which tools write compliant entries — measured comparison:

| Tool | Entry separator |
| --- | --- |
| Compress-Archive (5.1) | `\` (non-compliant) |
| Compress-Archive (7) | `/` |
| tar.exe (bundled with system32, bsdtar) | `/` |
| Python shutil.make_archive / zipfile | `/` |

## Who gets bitten

The classic case is the chain "pack on Windows, consume on Linux": a CI script uses 5.1's Compress-Archive to pack build artifacts, deployment packages, uploads; the artifacts go to a Linux server or container and get extracted, producing a pile of flat files with `\` in their names, and every script that looks for files by directory comes up empty. Docker build contexts, cross-machine distribution, sending a package to a colleague who only uses Linux — all count.

Here is a common one: CI on a Windows runner packs build artifacts into a zip with 5.1's Compress-Archive and uploads it as an artifact; the deployment script extracts it in a Linux container and looks for `dist/app.jar` — but what came out is a single file named `dist\app.jar`, the `dist/` directory does not exist, and the deployment fails. No step in the whole chain reports an error — the zip packed "successfully", extracted "successfully"; what broke is the directory structure, and it surfaces only when a script cannot find its file.

Conversely, if the package only ever flows within Windows (you pack it, you extract it, or you send it to someone also on Windows), you never touch it — the Windows extraction layer digests the non-compliant entries. That is why this pit stays invisible day to day and explodes precisely at the moment of crossing systems; and why no amount of testing on Windows catches it — only actually sending it to Linux shows it.

## How to fix it and how to check

If the package is going from Windows to Linux/a server, do not use 5.1's Compress-Archive. Three alternatives, all measured to write `/`:

- PowerShell 7's Compress-Archive (same command; the entries are `/` already).
- The bundled `tar.exe`: `tar.exe -a -cf out.zip sub` (bsdtar; `-a` picks the format from the extension).
- Python: `shutil.make_archive("out", "zip", root_dir, "sub")`.

Switching to any of the three carries no worry that compliance will make the package unextractable on Windows: `/` is the ZIP spec's separator, and Windows' extraction layer honors it too — a 7-built package extracts to a normal directory tree under Expand-Archive on Windows (measured). Forward slashes are cross-platform and have no side effects; the only thing to avoid is that one backslash from 5.1.

If you already packed with 5.1 and cannot repack in time, self-check before sending: list the entries, search for backslashes.

```powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [System.IO.Compression.ZipFile]::OpenRead("out.zip")
$bad = $z.Entries | Where-Object { $_.FullName.Contains('\') }
$z.Dispose()
if ($bad) { "$($bad.Count) entries use backslash separators" } else { "entries are compliant" }
```

On a hit, repack with any of the tools above; do not count on the extracting end's tolerance — most tools on Linux have none.

To inspect the package on the Linux side, one line of Python is enough:

```text
python -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); print([n for n in z.namelist() if chr(92) in n])" out.zip
```

An empty list `[]` means compliant; entry names carrying `\` mean 5.1 packed it. Verifying on the Linux side is closer to the real consumption environment than verifying on Windows — whatever you fear Linux will extract, verify it on Linux; do not verify on Windows and call it done (Windows' extraction layer tolerates, so verifying there proves nothing).

## The rule

The ZIP specification's entry paths use `/`; **Windows PowerShell 5.1's Compress-Archive writes `\`**: Windows tools digest the non-compliant entries they packed, so packing and extracting on the same machine shows nothing, and the package on Linux extracts into a pile of files with a literal `\` in their names — the directory tree gone entirely. For cross-system packages use 7's Compress-Archive, tar.exe, or Python's zipfile; all three write the compliant `/` (measured). If you already packed with 5.1, list the entries and search for `\` before sending.

---

Environment and reproduction: Windows build 26300.10251; Windows PowerShell 5.1.26100.10248, PowerShell 7.6.11; WSL Ubuntu 22.04.5 (Python 3.10.12); the probe scripts sit next to this article. Sources: MicrosoftDocs/PowerShell-Docs [#4975](https://github.com/MicrosoftDocs/PowerShell-Docs/issues/4975) (Compress-Archive path separator does not follow standard), github.com, accessed 2026-12-18; ZIP specification: PKWARE [.ZIP File Specification (APPNOTE)](https://pkwaredownloads.blob.core.windows.net/pem/APPNOTE.txt).
