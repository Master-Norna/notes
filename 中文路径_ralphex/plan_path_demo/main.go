package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

// The demo compares the branch-creation gate of umputun/ralphex for a plan
// file with a non-ASCII name. extractParent / extractMerged / gate are
// verbatim from the parent and the merge commit (#485). When git is on the
// PATH the e2e section feeds the gate the exact bytes git printed for the
// name, instead of typed-in lines.

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "demo:", err)
		os.Exit(1)
	}
}

func mustRun(dir string, name string, args ...string) string {
	cmd := exec.Command(name, args...)
	cmd.Dir = dir
	out, err := cmd.CombinedOutput()
	check(err)
	return string(out)
}

func writeFile(dir, rel, content string) {
	check(os.MkdirAll(filepath.Join(dir, filepath.Dir(rel)), 0o750))
	check(os.WriteFile(filepath.Join(dir, filepath.FromSlash(rel)), []byte(content), 0o600))
}

// e2e asks real git to print porcelain for a Chinese plan name and feeds the
// verbatim output to both gates.
func e2e() {
	if _, err := exec.LookPath("git"); err != nil {
		fmt.Println("== e2e skipped: git not on PATH ==")
		return
	}
	dir, err := os.MkdirTemp("", "ralphex-plan-path-")
	check(err)
	defer os.RemoveAll(dir)
	mustRun(dir, "git", "init", "-q", "-b", "main")
	mustRun(dir, "git", "-c", "user.name=demo", "-c", "user.email=demo@example.com",
		"commit", "-q", "--allow-empty", "-m", "init")

	plan := "docs/plans/修复登录.md"
	writeFile(dir, plan, "# Plan\n")
	porcelain := strings.TrimRight(mustRun(dir, "git", "status", "--porcelain", "-uall"), "\n")

	fmt.Println("== e2e: the plan file is the only dirty file (real git output) ==")
	fmt.Println("git status --porcelain -uall says:")
	fmt.Printf("  %s\n", porcelain)
	parent := gate(plan, porcelain, extractParent)
	merged := gate(plan, porcelain, extractMerged)
	fmt.Printf("parent gate: dirty = %v  ->  %s\n", parent, verdict(parent))
	fmt.Printf("merged gate: dirty = %v  ->  %s\n\n", merged, verdict(merged))

	// reverse direction: an ASCII plan next to an unrelated Chinese file must
	// still be reported, only the spelling changes
	writeFile(dir, "docs/plans/feature.md", "# Plan\n")
	plan2 := "docs/plans/feature.md"
	porcelain2 := strings.Join(nilOrLines(mustRun(dir, "git", "status", "--porcelain", "-uall")), "\n")
	fmt.Println("== e2e: ASCII plan next to an unrelated Chinese file ==")
	fmt.Println("git status --porcelain -uall says:")
	for _, line := range nilOrLines(porcelain2) {
		fmt.Printf("  %s\n", line)
	}
	parent2 := gate(plan2, porcelain2, extractParent)
	merged2 := gate(plan2, porcelain2, extractMerged)
	fmt.Printf("parent gate: dirty = %v  ->  %s\n", parent2, verdict(parent2))
	fmt.Printf("merged gate: dirty = %v  ->  %s\n\n", merged2, verdict(merged2))
}

func verdict(dirty []string) string {
	if len(dirty) > 0 {
		return "dirty non-empty: branch creation aborts"
	}
	return "dirty empty: branch creation proceeds"
}

func nilOrLines(out string) []string {
	out = strings.TrimRight(out, "\n")
	if out == "" {
		return nil
	}
	return strings.Split(out, "\n")
}

// matrix runs deterministic porcelain lines through both extractors without
// touching git.
func matrix() {
	fmt.Println("== matrix: typed porcelain lines through both extractors ==")
	cases := []struct {
		label string
		line  string
		plan  string
	}{
		{"ASCII plan", "?? docs/plans/feature.md", "docs/plans/feature.md"},
		{"Chinese plan (quoted by git)", `?? "docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"`, "docs/plans/修复登录.md"},
		{"quoted rename", `R  "old name.txt" -> "new name.txt"`, "new name.txt"},
		{"plain rename", "R  old.txt -> new.txt", "new.txt"},
		{"unterminated quote", `?? "docs/plans/broken.md`, ""},
	}
	for _, c := range cases {
		p, m := extractParent(c.line), extractMerged(c.line)
		fmt.Printf("%-28s parent = %q\n", c.label, p)
		fmt.Printf("%-28s merged = %q\n", "", m)
		if c.plan != "" {
			fmt.Printf("  plan %q: parent excludes = %v, merged excludes = %v\n",
				c.plan, strings.EqualFold(p, c.plan), strings.EqualFold(m, c.plan))
		}
	}
	fmt.Println()

	fmt.Println("== note ==")
	fmt.Println("gate aborts when dirty is non-empty (pkg/git/service.go:222-231):")
	fmt.Println(`  cannot create branch "修复登录": worktree has uncommitted changes`)
	fmt.Println(`  options: git stash && ralphex ... && git stash pop  # stash changes temporarily`)
	fmt.Println("The plan file is untracked, so git stash never touches it.")
}

func main() {
	e2e()
	matrix()
}
