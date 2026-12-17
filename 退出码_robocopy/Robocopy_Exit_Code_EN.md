# robocopy copies every file successfully and still exits with code 1: `-ne 0` marks success as failure

A scheduled backup job runs `robocopy /E` every night. When it finishes, every file is where it should be, and the exit code is 1. The check line in the script reads `if ($LASTEXITCODE -ne 0)`, so this run gets marked FAILED on the build page, and whoever is on call has to investigate a "failed backup" — the files are fine; the check is wrong. robocopy's exit code does not follow the usual "0 means success, non-zero means failure" convention. It is a bit flag: everything from 0 to 7 means this run finished its work, and only 8 or above means a real error. Microsoft's documentation says it plainly in the exit-code section: "Any value equal to or greater than 8 indicates that there was at least one failure during the copy operation."

## Measure the exit codes first

On this machine (Windows build 26300.10251) robocopy was run through nine scenarios. The probe script [probe-robocopy.ps1](probe-robocopy.ps1) sits next to this file, uses ASCII characters only, writes and deletes only under `%TEMP%`, and runs the same way in both shells:

| Scenario | Exit code | What the docs say |
| --- | --- | --- |
| First copy, destination does not exist | 1 | All files copied successfully |
| Source unchanged, run again | 0 | Nothing to copy, no errors |
| Extra file at the destination only | 2 | Extra files or directories at destination |
| One source file changed, plus an extra file | 3 | Copied plus extras present (1+2) |
| A file at the destination where the source has a directory of the same name | 5 | Copied plus mismatch (1+4) |
| Source directory does not exist | 16 | Serious error |
| Destination file held open by another process, `/R:0 /W:0` | 8 | Some files could not be copied |
| robocopy with no arguments at all | 16 | Serious error |

Two rows deserve a pause. First, the exit code 5 row: the documentation's exit-code table has no row for 4 — it jumps from 3 to 5 — yet the 5, 6, and 7 in that table all include bit 4 (5=1+4, 6=2+4, 7=1+2+4). **Bit 4 exists; it just never got a row of its own.** Put a file at the destination with the same name as a source directory, and the measured result is 5: a.txt copied, the mismatch recorded, nothing failed. Second, the exit code 8 row: I held the destination's a.txt open with an exclusive handle (`FileShare.None`), then changed the source file so robocopy would try to overwrite it. With `/R:0 /W:0` it returned 8 immediately, and stdout carried the full error:

```
ERROR 32 (0x00000020) Copying File ...\src\a.txt
The process cannot access the file because it is being used by another process.
```

ERROR 32 is a sharing violation, and the process holding the file was the handle I opened myself. This kind of "some files could not be copied" is retryable: wait for the holder to release the file, or use `/B` to go through backup privileges.

A word about the "extra files" in the exit code 2 row as well: they are leftovers on the destination (old backups, files someone dropped there by hand), and robocopy reports them but does not delete them by default. Deleting them is the job of `/MIR` (= `/E` + `/PURGE`) — but it deletes real files: if the source is ever emptied by mistake, the destination is emptied along with it. For backup jobs I prefer `/E` plus an occasional manual `/PURGE`.

## The exit code is a bit flag

Once you know it is a bit flag, every number makes sense: bit 1 = files were copied, bit 2 = extra files or directories at the destination, bit 4 = a mismatch, bit 8 = some files could not be copied, bit 16 = a serious error. The exit code is the sum of the bits that hit, which is why 3 means "copied plus extras", 5 means "copied plus mismatch", and 7 means all three at once. The docs list a few representative values; the rest are additions of the same bits.

![robocopy exit-code threshold axis: the 0–7 finished zone is combinations of bit 1 (files copied), bit 2 (extras at destination) and bit 4 (mismatch) — 3=1+2, 5=1+4, 6=2+4, 7=1+2+4; the solid red line at 8 is the real boundary, in the docs' words any value equal to or greater than 8 indicates at least one failure; the red dashed line marks where the common `-ne 0` check cuts — it paints the whole finished zone from 1 up as failure. Five bit chips along the bottom: 1 files copied, 2 extra files, 4 mismatch, 8 some files not copied, 16 serious error.](assets/fig1_exit_axis.png)

The most counterintuitive number is 1: the first successful copy is exactly 1. And the check most people write is `-ne 0`.

## How to write the check

In PowerShell, change the check to `-ge 8`:

```powershell
robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { Write-Error 'backup failed' }
```

`/NFL /NDL /NJH /NJS /NP` only quiet the output; they do not change the meaning of the exit code. Measured after one successful copy (exit=1): `-ne 0` reports BACKUP FAILED, `-ge 8` reports OK. Batch scripts have the same trap with the polarity reversed: `if errorlevel N` already means "greater than or equal to N", so `if errorlevel 8` is correct by construction, while `if errorlevel 1` marks a successful copy as failed just the same. Measured in cmd against the same exit=1: errorlevel 1 reports FAILED, errorlevel 8 reports OK.

The other direction fails too: treating 0 as "something happened". Zero means "the destination already has everything; this run had nothing to do". That is the normal state of an idempotent scheduled job, and a script that alerts on 0 starts firing false alarms from its second run onward.

To preview before copying, add `/L`: list only, copy nothing, exit-code semantics unchanged. Measured: `/L` on a fresh tree returns 1, `/L` after the real copy returns 0 — the same as a real run. In CI you can run `/L` first to see what would move, then run for real.

## 8 and 16, and the default retries

8 and 16 look alike; they are different animals. 8 means "some files could not be copied": the file is locked, permissions are missing, the network dropped — the command itself ran to the end, only some files did not make it. That is retryable. 16 means "the command itself did not run": bad syntax, a source path that does not exist, no permission. Measured: a missing source and no arguments both return 16, and not a single file is touched.

The 8 class hides a trap more subtle than the misjudged check: robocopy defaults to `/R:1000000 /W:30` — one million retries per failed file, 30 seconds apart. When a file is locked, the job does not "fail"; it "hangs": a million retries times 30 seconds is about 347 days, which in a scheduled task or CI shows up as a job that never finishes, neither succeeding nor failing. Microsoft's own mirror example in the docs carries `/R:2 /W:5`; copy that. Measured: with `/R:0 /W:0` a locked file returns 8 immediately.

## Errors do not go to stderr

One more fact that sends troubleshooting in the wrong direction: **robocopy prints its errors to stdout**. Measured on the missing-source scenario with the two streams redirected separately: stdout carries the ERROR line, stderr is 0 bytes. Every habitual tool comes up empty — `2>&1` captures nothing extra, `$ErrorActionPreference = 'Stop'` never fires, try/catch never catches. Output and errors share one stream, and the exit code is the only failure signal. robocopy is a native exe, so none of this depends on which shell calls it: the whole matrix was run under both Windows PowerShell 5.1 and 7.6, line for line identical.

One shell quirk along the way: in PowerShell 5.1, redirecting robocopy's output to a file with `1>` writes UTF-16LE (file header FF FE); in 7 the same command writes plain text. Same command, two versions, two encodings on disk. For logs use `/LOG:` or `/LOG+:` — the docs' own advice is to write a log and verify afterwards — and leave shell redirection out of it.

## The rule

"Non-zero means failure" is the convention of most commands. robocopy does not follow it. **Everything from 0 to 7 means this run finished; only 8 or above is a real error.** Before writing `-ne 0` in a script, ask one question first: does the tool I am calling follow this convention?

---

Environment and reproduction: Windows build 26300.10251, Windows PowerShell 5.1.26100.10248 and PowerShell 7.6.11 (identical matrix results); the probe script next to this file covers the nine scenarios, the `/L` dry-run, stream separation and redirection encoding, and the PowerShell and cmd check comparisons. Exit-code semantics, retry defaults, and the quotation come from Microsoft's robocopy documentation (the "Exit (return) codes" section, accessed 2026-12-17).