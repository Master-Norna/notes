package main

import (
	"testing"
)

// The upstream tests for #485 run against a real git repository
// (external_test.go:598, 615, 1063, 1068). These are the same expectations
// on the extracted functions, so the demo suite does not need git on PATH.

func TestChinesePlanExcludedAfterFix(t *testing.T) {
	line := `?? "docs/plans/\344\277\256\345\244\215\347\231\273\345\275\225.md"`
	plan := "docs/plans/修复登录.md"

	parent := gate(plan, line, extractParent)
	if len(parent) == 0 {
		t.Fatal("parent: the quoted Chinese plan must NOT be excluded (that is the bug)")
	}
	if parent[0] != line[3:] {
		t.Fatalf("parent: expected the raw quoted path %q, got %q", line[3:], parent[0])
	}

	merged := gate(plan, line, extractMerged)
	if len(merged) != 0 {
		t.Fatalf("merged: the unquoted plan must be excluded, got %v", merged)
	}
}

func TestOtherChineseFileStillReported(t *testing.T) {
	line := `?? "docs/plans/\345\205\266\344\273\226.md"` // docs/plans/其他.md
	plan := "docs/plans/feature.md"

	parent := gate(plan, line, extractParent)
	if len(parent) != 1 || parent[0] != line[3:] {
		t.Fatalf("parent: expected the quoted other file reported, got %v", parent)
	}
	merged := gate(plan, line, extractMerged)
	if len(merged) != 1 || merged[0] != "docs/plans/其他.md" {
		t.Fatalf("merged: expected the readable other file reported, got %v", merged)
	}
}

func TestQuotedRename(t *testing.T) {
	line := `R  "old name.txt" -> "new name.txt"`
	if got := extractParent(line); got != `"new name.txt"` {
		t.Fatalf("parent: rename with quotes keeps the quotes, got %q", got)
	}
	if got := extractMerged(line); got != "new name.txt" {
		t.Fatalf("merged: rename with quotes unquotes, got %q", got)
	}
}

func TestPlainRenameUnchanged(t *testing.T) {
	line := "R  old.txt -> new.txt"
	if got := extractParent(line); got != "new.txt" {
		t.Fatalf("parent: plain rename, got %q", got)
	}
	if got := extractMerged(line); got != "new.txt" {
		t.Fatalf("merged: plain rename, got %q", got)
	}
}

func TestUnterminatedQuotePassesThrough(t *testing.T) {
	line := `?? "docs/plans/broken.md`
	if got := extractParent(line); got != line[3:] {
		t.Fatalf("parent: unterminated quote, got %q", got)
	}
	if got := extractMerged(line); got != line[3:] {
		t.Fatalf("merged: failed Unquote must return the path as it came, got %q", got)
	}
}

func TestAsciiUnchanged(t *testing.T) {
	line := "?? docs/plans/feature.md"
	if got := extractParent(line); got != "docs/plans/feature.md" {
		t.Fatalf("parent: ASCII, got %q", got)
	}
	if got := extractMerged(line); got != "docs/plans/feature.md" {
		t.Fatalf("merged: ASCII, got %q", got)
	}
}
