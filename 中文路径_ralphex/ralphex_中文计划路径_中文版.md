# 计划文件叫 `修复登录.md`，ralphex v1.7.0 在动手之前停住

临时仓库里写一个计划文件 `docs/plans/修复登录.md`，`git status --porcelain -uall` 对它给出的这一行是：

```text
?? "docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"
```

四个汉字，12 个字节，变成 36 个八进制数，外套一对双引号。ralphex 建分支前要先问一句「除计划文件之外还有没有别的 dirty 文件」，拿这一行和调用方手里的 `docs/plans/修复登录.md` 比——对齐多少次都对不上。门禁判定有没提交的改动，运行在开始任何工作之前中止，报错列出的文件清单里那一行，正是它自己要执行的那个计划文件，以 C 转义的形式。

受影响的不只是中文：git 对任何含非 ASCII 字节的文件名都这么引，日文、韩文、西语重音、emoji 在内。这个比较点从 2026 年 2 月功能引入起就长这样，到现在的最新发行版 [v1.7.0](https://github.com/umputun/ralphex/releases/tag/v1.7.0)（2026-09-07）都带着它；修复在 [ralphex #485](https://github.com/umputun/ralphex/pull/485) 里，2026-11-22 进 `main`，到今天（2026-12-01）尚未随任何发行版出去。手头版本避开它只有两条路：计划文件用 ASCII 名，或先把计划提交进默认分支。

## 一个引号，一个裸名

门禁在 `preparePlanBranch` 里：`hasChangesOtherThan` 跑 `git status --porcelain -uall`——`-uall` 把未跟踪的逐个列出、不按目录折叠，一个新计划就是单独的一行 `??`。逐行取路径，和计划文件的相对路径比较，不相等的才算「别人的改动」：

```go
filePath := e.extractPathFromPorcelain(line)
if strings.EqualFold(filePath, rel) {
    continue
}
dirty = append(dirty, filePath)
```

`rel` 是调用方手里的名字：正斜杠相对路径，裸名。这一例里，比较就是拿 `EqualFold` 比 `"docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"` 与 `docs/plans/修复登录.md`。开头的引号把整串挪开一位：`docs/plans/` 的 11 个字符从第二格起照原顺序列着，12 位以后一边是八进制转义、一边是汉字，逐位比没有一个位置相同。`extractPathFromPorcelain` 在修复前只做两件事——

```go
path := line[3:]   // 跳过状态码 XY 和一个空格
if idx := strings.Index(path, " -> "); idx >= 0 {   // rename 取右段
    path = path[idx+4:]
}
return path
```

状态码跳过、rename 切分，到此为止。git 输出里那对引号，它没打算处理。

而 [`core.quotePath`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-corequotePath) 默认是 `true`：路径含非 ASCII 或控制字节时，porcelain 把它整体 C 引号化，字节逐个写成八进制。两边各说各话，`strings.EqualFold` 再宽容也只豁免大小写。

![同一个文件在比较里的两种形态：git 印出 C 引号形式，调用方手里是裸名——修前逐位比没有一个位置相同，唯一的 dirty 文件算成别人的改动；修后 unquote 把引号形式折回裸名，比较相等、门禁放行](assets/quote-align.png)

## 同一行比较，第三次修

这个 `EqualFold` 不是原文。同一处比较，前两次各修一种路径形状：

| 时间 | 提交 | 形状 | 改法 |
| --- | --- | --- | --- |
| 2026-02-24 | [`8e5159ad`](https://github.com/umputun/ralphex/commit/8e5159ad) | 功能引入 | `filePath == rel` 直比 |
| 2026-04-03 | [`03c08660`](https://github.com/umputun/ralphex/commit/03c08660) | macOS 大小写不敏感文件系统，`My-Plan.md` 对 `my-plan.md` | 换成 `strings.EqualFold` |
| 2026-09-01 | [`6f0ebeea`](https://github.com/umputun/ralphex/commit/6f0ebeea)（[#454](https://github.com/umputun/ralphex/pull/454)） | Windows 上 `filepath.Rel` 出反斜杠，git 永远报正斜杠 | `toRelative` 的返回加 `filepath.ToSlash` |

四月那次不止改了比较：新增一个 `resolveFilesystemCase`，在 `CreateBranchForPlan`、`CreateWorktreeForPlan`、`CommitPlanFile` 的 `git add` 之前各加一行，把计划文件名按盘上的大小写捋直——macOS 上两个只差大小写的名字指向同一个文件，git 却按写进盘上的那个报。

#454 留下的注释，字面就是这次 bug 的前传：

> an unconverted result would never match the paths git reports back

每次修完，比较在一种平台上同形了，**下一种形状留给下一次修**——git 那头的形状修过，ralphex 自己这头的也修过。引号这种，恰好排在最后。

## 报错里的「解药」不救未跟踪文件

PR 描述里记了当时的真实报错：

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

前两个选项在最常见的场景里失效。那个场景是**新写的计划，untracked**——ralphex 的正常流程是发现计划是唯一的 dirty 文件时替它提交到特性分支，「计划文件自己脏着」是正常状态。`git stash` 不带 `-u` 只收已跟踪的改动，`git commit -a` 也只暂存它已经跟踪的文件的修改：两条路都把未跟踪的文件留在原地，`??` 那一行始终还在，门禁始终拦着。第三条 `--review` 是 review-only 模式：这次运行不建分支、不动代码。

分支名同样从计划文件名推：`ExtractBranchName` 去掉 `.md` 扩展名、开头的日期前缀和前导连字符，别的不动。所以报错标题里的分支名就是 `修复登录`，清单里是同一个文件的转义形式——一次错误里，计划文件以两个名字出场。

这个门禁只在非 worktree 模式致命；worktree 模式下同样的 dirty 判定只打一条 warning。

## 修法是五行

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

生产代码 +8 行，三行注释，五行逻辑，加在 rename 切分之后、`return` 之前。边界收得很紧：开头不是双引号的路径一个字节不碰；`Unquote` 失败（引号没闭合）就原样返回，不猜。rename 的顺序也没变：`R  "old name.txt" -> "new name.txt"` 仍是先取 `-> ` 右段、再解引号。PR 描述的说法是切分在前，两个带引号的半段各自照常工作，上游测试专门钉了这一条。

从输入侧根治是另一条路：`git status --porcelain -z`，换 NUL 分隔、不再引号化。PR 里明确不做——那要动 `hasChangesOtherThan` 和 `fileHasChanges` 共同依赖的整行约定，「值得单独做一次改动，这次留在解析边界」。同一文件里 `-z` 不是没人用过：`diffFingerprint` 读未跟踪文件就用 `ls-files -z --others --exclude-standard`，注释写着「safe for filenames with special characters」。

## 让真 git 开口

复现工程把两版 `extractPathFromPorcelain` 逐字取出（去 receiver），再配上调用方那个循环；e2e 建一个真实的临时 git 仓库——`git init -b main`、一个空提交、加那个未跟踪的计划文件，没有别的变量——取 `git status --porcelain -uall` 的**原始输出**喂两个 gate：

| 场景 | git 给出的行 | 修前 | 修后 |
| --- | --- | --- | --- |
| 中文计划是唯一 dirty（真实仓库） | `?? "docs/plans/\344\277\256…"` | 清单列出 C 转义行，中止 | 被排除，放行 |
| 计划是 ASCII，中文文件是别人的改动 | `?? feature.md` 行 + 上述中文行 | 清单是 C 转义名，中止 | 清单是 `docs/plans/修复登录.md`，中止 |
| ASCII 计划 | `?? docs/plans/feature.md` | 排除，放行 | 排除，放行 |
| 带引号的 rename | `R  "old name.txt" -> "new name.txt"` | `"new name.txt"`（带引号） | `new name.txt` |
| 不带引号的 rename | `R  old.txt -> new.txt` | `new.txt`，排除 | `new.txt`，排除 |
| 未闭合引号 | `?? "docs/plans/broken.md` | 原样 | 原样 |

前两行都来自同一次真实运行：父版把 C 转义名当成脏文件，门禁停在「建分支之前」；合并版排除计划、放行，第二行两个版本都判中止——确实有别的 dirty 文件——差别在清单给的是 C 转义名还是真名。后四行是手定的 porcelain 行，三行逐字未变：修前修后返回同一个字符串。工程在 `中文路径_ralphex/plan_path_demo/`，`go run .`（e2e 需要 git 在 PATH），`go test` 六例全过：上游新增的四个子测试（`external_test.go` 598、615、1063、1068 行）与表里各行同形，只是 demo 里反向的脏文件换了个名字，其余行是定给自己的边界。上游自己的端到端测试把面放得更宽：同一个仓里三个计划名 `login.md`、`修复登录.md`、`добавить-вход.md`，修前两个非 ASCII 的中止，修后三个都建出分支。

下一次我要解析某个工具的输出、再拿它和另一个输入做匹配时，会先问一件事：输出端对奇怪输入有几种表示，比较端是不是每一种都对得上。对齐的方式可以只有一种，表示的种类得数清楚。

上游：`umputun/ralphex`，[#485](https://github.com/umputun/ralphex/pull/485)，父提交 [904f2302](https://github.com/umputun/ralphex/commit/904f23025dd7390528585841fc3c1543b23c559e)，合并提交 [01480a40](https://github.com/umputun/ralphex/commit/01480a40f743a1cbedc200ea1c3dbde95af144a8)。
