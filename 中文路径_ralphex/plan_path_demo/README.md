# plan path demo

对比 umputun/ralphex 建分支门禁（`preparePlanBranch` → `hasChangesOtherThan`）
在计划文件名为非 ASCII（如中文）时、修复前后的行为。

- `extractParent` / `extractMerged` 逐字取自父提交 `904f23025dd7390528585841fc3c1543b23c559e`
  与合并提交 `01480a40f743a1cbedc200ea1c3dbde95af144a8`（PR
  [#485](https://github.com/umputun/ralphex/pull/485)）的
  `pkg/git/external.go:577` `extractPathFromPorcelain`，去掉 receiver。
- `gate` 是调用方循环（`pkg/git/external.go:313-325` `hasChangesOtherThan`
  的 porcelain 解析段），git 调用与 `toRelative` 换成入参。

## 跑法

```sh
go run .        # e2e 需要 git 在 PATH；没有 git 时 e2e 段跳过，matrix 照跑
go test ./...   # 不依赖 git
```

e2e 段建一个真实临时仓库：`git init`、空提交、写一个未跟踪的
`docs/plans/修复登录.md`，取 `git status --porcelain -uall` 的**原始输出**
喂给两个 gate；反向场景再写一个 ASCII 计划文件，让中文文件当"别人的改动"。
临时目录跑完即删。

上游源码见 `.yan/ralphex-plan-path/source/` 两棵树；`LICENSE` 为上游 MIT（逐字）。
