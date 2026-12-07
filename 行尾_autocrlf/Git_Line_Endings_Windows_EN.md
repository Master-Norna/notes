# Clone a repo on Windows and the same file's SHA-256 changes: Git rewrote the line endings at checkout

Same source, same commit. Checked out with `core.autocrlf=false` the file is 4 bytes; with `true` it is 6. The SHA-256 moves from `911169dd…` to `58055bdc…`.

Nothing is broken, neither the file nor Git. `core.autocrlf` turned LF into CRLF during checkout, and the hasher sees the bytes after the conversion.

Try it on a repository with two files: `lf.txt` is `a\nb\n` when committed, `crlf.txt` is `a\r\nb\r\n`. Clone it once with `core.autocrlf=true` and once with `false`:

| Where | Size | SHA-256 | Bytes on disk |
| --- | --- | --- | --- |
| `lf.txt` in the object store | 4 | `911169dd…` | `61 0a 62 0a` |
| Working copy, `autocrlf=false` | 4 | `911169dd…` | `61 0a 62 0a` |
| Working copy, `autocrlf=true` | 6 | `58055bdc…` | `61 0d 0a 62 0d 0a` |
| Working copy, `autocrlf=true` with `*.txt -text` | 4 | `911169dd…` | `61 0a 62 0a` |

On the `autocrlf=true` row, `lf.txt` hashes exactly like `crlf.txt` — the two files are now the same bytes on disk.

## `git status` is clean anyway

In the `autocrlf=true` clone, `git hash-object lf.txt` returns `422c2b7a…`, the blob in the object store, and `git status --porcelain` prints nothing.

Git does not hash the bytes on disk directly. It runs the working copy through `.gitattributes` and `core.autocrlf` first. Checkout turns LF into CRLF, commit turns CRLF back into LF, the two cancel out, and the object store keeps LF.

External hashers are outside that filter. `Get-FileHash`, `sha256sum`, an installer's checksum, the hash recorded in `provenance.json` — all of them read the bytes on disk. Neither side is wrong; they measure different layers.

`core.autocrlf` has three common values, and the difference sits exactly at those two ends:

| Value | On commit | On checkout | Fits |
| --- | --- | --- | --- |
| `true` | CRLF → LF | LF → CRLF | Windows, code only |
| `input` | CRLF → LF | no conversion | Write on Windows, keep LF in the repo |
| `false` | no conversion | no conversion | Snapshots, byte-for-byte verification |

Git for Windows writes `true` into the system config at install time, so a fresh machine converts from its first clone. `git config --system core.autocrlf` shows it; an empty output means it is not set.

Git decides whether a file is text by looking for a NUL in the first stretch of bytes. No NUL, text; NUL, binary. It does not look at the extension, nor at whether Windows opens it on a double-click: an all-ASCII `.bin` counts as text, a `.txt` with a NUL counts as binary. That is the rule `text=auto` uses.

`-text` bypasses the rule: no detection, no conversion. It does not stop Git from diffing; without a NUL, diff still works line by line.

The accident also runs the other way: working copy in CRLF, `core.autocrlf=false`, and `git add` stores CRLF in the object store. Someone clones on Linux, every line gains a `\r`, the first line of a script becomes `#!/bin/bash\r`, and it fails with `bad interpreter: No such file or directory`. `git ls-files --eol` shows `i/crlf w/crlf`, and it is visible at a glance.

## When you hit this

Any file that must match byte for byte: an upstream source snapshot checked against `SHA256SUMS`, a reproducible build that has to produce the same binary on two machines, bytes under `fixtures/` asserted by hash in tests, a release check that compares remote raw bytes with local ones.

In this notebook repository, `vendor/` and `fixtures/` carry `-text`, for the first reason: the upstream snapshot is verified byte for byte, and once a Windows checkout had turned LF into CRLF, not one SHA-256 in the provenance file matched. The same file gives one value on Linux and another on Windows, and both open and run fine.

## `-text` is not "treat it as binary"

`-text` in `.gitattributes` only switches off end-of-line conversion; it does not mark the file binary. Git still diffs it as text and merges it by line; checkout and commit leave the bytes alone.

Three forms:

| Form | Meaning |
| --- | --- |
| `* text=auto` | Git decides; text files are converted per platform on checkout |
| `*.txt text` | Force text; convert according to `core.eol` / `core.autocrlf` |
| `*.txt -text` | No conversion; working copy and object store agree byte for byte |

`-text` takes precedence over `core.autocrlf`. In the experiment above the `autocrlf=true` clone still got 4 bytes because `.gitattributes` speaks first.

The attribute often confused with it is `eol=lf`:

| Attribute | Working copy | On commit | Still text |
| --- | --- | --- | --- |
| `*.txt text eol=lf` | forced LF | CRLF → LF | Yes, line diff and merge |
| `*.txt -text` | as stored | as stored | Yes, but Git does not treat it as needing conversion |

`eol=lf` answers "do not give me CRLF on checkout"; `-text` answers "do not touch a single byte". Snapshots, fixtures and baseline files want the latter; source code is better served by the former, which at least keeps line-based merges.

What needs pinning is usually a whole directory:

```text
**/vendor/** -text
**/fixtures/** -text
```

Those two lines live in the repository and travel with the commit. `core.autocrlf` is local to each machine, and whoever clones may not share your setting. To guarantee them the same bytes, write it into `.gitattributes` rather than changing only your own config.

## Which layer are you verifying

Three hashes can be computed for one file; decide which one you are comparing:

```powershell
# bytes in the working copy
Get-FileHash .\lf.txt -Algorithm SHA256

# the hash that would enter the object store if you committed now (filtered by attributes)
git hash-object .\lf.txt

# the hash of the blob in the object store
git rev-parse HEAD:lf.txt

# raw bytes in the object store
git cat-file blob HEAD:lf.txt > blob.bin
```

The first two diverge in an `autocrlf=true` clone: `Get-FileHash` gives `58055bdc…`, `git hash-object` gives `422c2b7a…`. The third is the same in both clones. The fourth goes with the third and yields the 4 bytes of LF.

`git archive` skips the working-copy filters as well:

```text
git archive --format=tar -o export.tar HEAD
```

The exported `lf.txt` is 4 bytes of LF, matching the object store. To check whether the committed tree runs, use it or `git clone`; do not take the working copy's hash for the tree's hash.

`git ls-files --eol` lists the end-of-line state of the whole repository at once:

```text
i/lf    w/crlf  attr/                 	lf.txt
i/lf    w/lf    attr/-text            	snapshot.txt
```

`i/` is the index, `w/` the working copy, `attr/` the attribute in effect. `i/lf w/crlf` is exactly what `autocrlf=true` should look like; a file with `attr/-text` should agree on both ends. Find the batch where `w/` and `i/` disagree before deciding whether to change the attribute or the config; it is faster than hashing one file at a time.

## The few lines between remote raw and local

After a push, comparing bytes against GitHub's raw URL runs into another kind of difference: the local working copy is CRLF, raw is LF, and the byte counts differ by exactly the number of lines. That is not a bad push.

Compare the blob from the object store:

```text
git cat-file -p HEAD:path/file.txt > local.bin
```

`git cat-file` returns the object store's bytes and is unaffected by checkout settings. If it matches raw, the repository holds the right bytes and only the local checkout changed line endings. If raw matches the working copy while the object store differs, that is when you pushed the wrong thing.

## Already cloned wrong: how to get LF back

Deleting the file and running `git checkout --` is not enough. The default checkout still goes through `autocrlf=true` and brings back 6 bytes:

```text
Remove-Item lf.txt
git checkout -- lf.txt                 # 6 bytes
git checkout-index --force -- lf.txt   # 6 bytes
```

Either switch conversion off for this one checkout:

```text
git -c core.autocrlf=false checkout -- lf.txt   # 4 bytes
```

Or make `.gitattributes` speak first (`-text`), then delete and check out again. Files already on disk are not rewritten when the attribute changes; they have to pass through checkout once more.

If the whole machine should see raw bytes, set `core.autocrlf` to `false`:

```text
git config --global core.autocrlf false
```

The price is that Git no longer turns CRLF into LF on commit, and the repository starts to hold mixed endings. Whether that price is worth paying depends on whether the repository is mostly source or mostly snapshots.

When comparing a file's hash across machines, first ask which layer is being compared: working copy, index, or object store. For files that must match byte for byte, write `-text` into `.gitattributes` so it travels with the commit; if you only want one less conversion on your own machine, `core.autocrlf` is enough.
