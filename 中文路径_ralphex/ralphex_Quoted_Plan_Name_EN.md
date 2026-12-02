# A plan file named `修复登录.md`, and ralphex v1.7.0 stops before any work

A plan file `docs/plans/修复登录.md` in a scratch repository — `git status --porcelain -uall` reports it as:

```text
?? "docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"
```

Four Chinese characters, 12 bytes, become 36 octal digits wrapped in a pair of double quotes. Before ralphex creates its branch it asks one thing — "are there dirty files other than the plan?" — and compares that line with the caller's `docs/plans/修复登录.md`. However many times you align them, they do not align. The gate finds uncommitted changes, the run aborts before any work begins, and the file list in the error shows, in C-escaped form, the very plan file it is about to execute.

What is affected is not only Chinese: git quotes any filename holding non-ASCII bytes — Japanese, Korean, accented Latin, emoji. This comparison point has looked like this since the feature landed in February 2026, and it is still in the newest release, [v1.7.0](https://github.com/umputun/ralphex/releases/tag/v1.7.0) (2026-09-07); the fix is in [ralphex #485](https://github.com/umputun/ralphex/pull/485), merged to `main` on 2026-11-22, and as of 2026-12-01 it has not shipped in any release. There are two ways around it on a current version: give the plan file an ASCII name, or commit the plan to the default branch first.

## A quoted form against a plain name

The gate lives in `preparePlanBranch`: `hasChangesOtherThan` runs `git status --porcelain -uall` — `-uall` lists untracked files one by one instead of collapsing by directory, so a fresh plan is its own `??` line. The path of each line is extracted and compared with the plan's relative path; only the unequal ones count as "someone else's changes":

```go
filePath := e.extractPathFromPorcelain(line)
if strings.EqualFold(filePath, rel) {
    continue
}
dirty = append(dirty, filePath)
```

`rel` is the name the caller holds: a slash-relative path, plain. In this case the comparison is `EqualFold` between `"docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"` and `docs/plans/修复登录.md`. The leading quote shifts the whole string by one cell: the 11 characters of `docs/plans/` run in their original order starting from the second cell, and beyond the 12th position one side is octal escapes and the other is Chinese characters — cell by cell, not one position matches. Before the fix, `extractPathFromPorcelain` did exactly two things —

```go
path := line[3:]   // skip the status code XY and one space
if idx := strings.Index(path, " -> "); idx >= 0 {   // rename: take the right side
    path = path[idx+4:]
}
return path
```

Skip the status code, split the rename, done. The pair of quotes in git's output was not meant to be handled.

And [`core.quotePath`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-corequotePath) defaults to `true`: when a path holds non-ASCII or control bytes, porcelain C-quotes it whole, each byte written out in octal. The two sides speak past each other, and `strings.EqualFold`, as tolerant as it is, exempts only case.

![The same file in two comparison forms: git prints the C-quoted form while the caller holds the plain name — before the fix no position matches cell by cell and the only dirty file counts as someone else's; after, unquote folds the quoted form back, the comparison passes and the gate lets the run through](assets/quote-align.png)

## The same comparison, fixed for the third time

This `EqualFold` is not the original. The same comparison, two earlier fixes for two different path shapes:

| when | commit | shape | change |
| --- | --- | --- | --- |
| 2026-02-24 | [`8e5159ad`](https://github.com/umputun/ralphex/commit/8e5159ad) | feature born | `filePath == rel` direct compare |
| 2026-04-03 | [`03c08660`](https://github.com/umputun/ralphex/commit/03c08660) | macOS case-insensitive filesystem: `My-Plan.md` vs `my-plan.md` | switch to `strings.EqualFold` |
| 2026-09-01 | [`6f0ebeea`](https://github.com/umputun/ralphex/commit/6f0ebeea) ([#454](https://github.com/umputun/ralphex/pull/454)) | on Windows `filepath.Rel` yields backslashes; git always reports forward slashes | append `filepath.ToSlash` to `toRelative`'s result |

The April fix changed more than the comparison: it added `resolveFilesystemCase` with one line before each `git add` in `CreateBranchForPlan`, `CreateWorktreeForPlan`, and `CommitPlanFile`, straightening the plan's name to the case on disk — on macOS two names differing only in case point at the same file, but git reports the one written to disk.

The comment #454 left behind is, word for word, the preamble to this bug:

> an unconverted result would never match the paths git reports back

Each fix makes the comparison agree on one platform, and **the next shape is left for the next fix** — the shape on git's side has been fixed, and the shape on ralphex's own side as well. The quoted shape happened to be last in line.

## The antidote in the error does not save untracked files

The PR description records the real error at the time:

```text
cannot create branch "修复登录": worktree has uncommitted changes

uncommitted files:
  "docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"

ralphex needs to create a feature branch from master to isolate plan work.

options:
  git stash && ralphex docs/plans/修复登录.md && git stash pop   # stash changes temporarily
  git commit -am "wip"                       # commit changes first
  ralphex --review                           # skip branch creation (review-only mode)
```

The first two options fail in the most common case — **a plan just written, untracked**: ralphex's normal flow is that when the plan file is the only dirty file, it commits it to a feature branch for it, so "the plan file dirty by itself" is a normal state. `git stash` without `-u` only takes tracked changes, and `git commit -a` only stages modifications to files it already tracks: both leave an untracked file where it is, the `??` line stays, and the gate keeps blocking. The third, `--review`, is review-only mode: this run creates no branch and touches no code.

The branch name is derived from the plan filename the same way: `ExtractBranchName` strips the `.md` extension, a leading date prefix, and a leading hyphen, and leaves the rest alone. So the branch name in the error's title is `修复登录`, while the list shows the same file in escaped form — one error, and the plan file appears under two names.

This gate is only fatal in non-worktree mode; in worktree mode the same dirty judgment prints a warning.

## The fix is five lines

```diff
+	// git C-quotes a path holding non-ASCII or control bytes (core.quotePath defaults to true),
+	// so a name in a non-Latin script arrives as "\344\277\256...". unquote it back to the plain
+	// name, otherwise comparing it to the path the caller holds never matches.
+	if strings.HasPrefix(path, `"`) {
+		if unquoted, err := strconv.Unquote(path); err == nil {
+			return unquoted
+		}
+	}
 	return path
```

Production code +8 lines: three of comment, five of logic, added after the rename split and before the `return`. The boundaries are kept tight: a path that does not start with a double quote is not touched at the byte level; if `Unquote` fails (unbalanced quote) it returns as-is, no guessing. The rename order is unchanged: `R  "old name.txt" -> "new name.txt"` still takes the right side of `-> ` first, then unquotes. The PR description's claim is that the split comes first and the two quoted halves each work as usual; the upstream test pins exactly that.

Fixing it on the input side is another road: `git status --porcelain -z`, NUL-separated and no longer quoted. The PR explicitly does not do it — that would touch the whole-line convention both `hasChangesOtherThan` and `fileHasChanges` rely on; "worth its own change, left at the parse boundary this time." `-z` is not unused in the same file: `diffFingerprint` reads untracked files with `ls-files -z --others --exclude-standard`, commented "safe for filenames with special characters."

## Letting real git speak

The repro project lifts both versions of `extractPathFromPorcelain` out verbatim (receiver removed) and pairs them with the caller's loop; the e2e builds a real temporary git repository — `git init -b main`, one empty commit, the untracked plan file added, no other variables — and feeds the **raw output** of `git status --porcelain -uall` to both gates:

| scenario | git's line | before the fix | after the fix |
| --- | --- | --- | --- |
| Chinese plan is the only dirty file (real repo) | `?? "docs/plans/\344\277\256…"` | list carries the C-escaped line, aborts | excluded, passes |
| ASCII plan; the Chinese file is someone else's change | `?? feature.md` line + the Chinese line above | list is the C-escaped name, aborts | list is `docs/plans/修复登录.md`, aborts |
| ASCII plan | `?? docs/plans/feature.md` | excluded, passes | excluded, passes |
| quoted rename | `R  "old name.txt" -> "new name.txt"` | `"new name.txt"` (still quoted) | `new name.txt` |
| unquoted rename | `R  old.txt -> new.txt` | `new.txt`, excluded | `new.txt`, excluded |
| unbalanced quote | `?? "docs/plans/broken.md` | as-is | as-is |

The first two rows both come from one real run: the parent build treats the C-escaped name as a dirty file, and the gate stops "before branch creation"; the merged build excludes the plan and passes. On the second row both versions abort — there really is another dirty file — and the difference is whether the list shows the C-escaped name or the real one. The last four rows are hand-set porcelain lines, and on three of them the return is verbatim unchanged: before and after give the same string. The project is in `中文路径_ralphex/plan_path_demo/`; `go run .` (the e2e needs git on PATH), `go test` passes all six: the four new upstream subtests (lines 598, 615, 1063, 1068 of `external_test.go`) are the same shape as the table rows, only the demo's reversed dirty file getting a different name; the rest are my own boundary cases. Upstream's own end-to-end test widens the surface: three plan names in one repository, `login.md`, `修复登录.md`, `добавить-вход.md`; before the fix the two non-ASCII names abort, after it all three get their branches.

Next time I parse a tool's output and match it against another input, the first thing I ask: how many representations does the output side use for odd input, and does the comparison side answer every one of them? The alignment can be one way; the number of representation kinds has to be counted.

Upstream: `umputun/ralphex`, [#485](https://github.com/umputun/ralphex/pull/485), parent commit [904f2302](https://github.com/umputun/ralphex/commit/904f23025dd7390528585841fc3c1543b23c559e), merge commit [01480a40](https://github.com/umputun/ralphex/commit/01480a40f743a1cbedc200ea1c3dbde95af144a8).
