package main

import (
	"strconv"
	"strings"
)

// extractParent is externalBackend.extractPathFromPorcelain
// (pkg/git/external.go:577-588) as of the parent commit
// 904f23025dd7390528585841fc3c1543b23c559e, receiver removed, otherwise verbatim.
func extractParent(line string) string {
	if len(line) < 4 {
		return ""
	}
	// skip the 2-char status code and space
	path := line[3:]
	// handle renames: "XY old -> new"
	if idx := strings.Index(path, " -> "); idx >= 0 {
		path = path[idx+4:]
	}
	return path
}

// extractMerged is the same function as of the merge commit
// 01480a40f743a1cbedc200ea1c3dbde95af144a8 (umputun/ralphex#485),
// receiver removed, otherwise verbatim.
func extractMerged(line string) string {
	if len(line) < 4 {
		return ""
	}
	// skip the 2-char status code and space
	path := line[3:]
	// handle renames: "XY old -> new"
	if idx := strings.Index(path, " -> "); idx >= 0 {
		path = path[idx+4:]
	}
	// git C-quotes a path holding non-ASCII or control bytes (core.quotePath defaults to true),
	// so a name in a non-Latin script arrives as "\344\277\256...". unquote it back to the plain
	// name, otherwise comparing it to the path the caller holds never matches.
	if strings.HasPrefix(path, `"`) {
		if unquoted, err := strconv.Unquote(path); err == nil {
			return unquoted
		}
	}
	return path
}

// gate is the caller loop of externalBackend.hasChangesOtherThan
// (pkg/git/external.go:313-325), with the git call and toRelative replaced:
// porcelain output is fed in, the plan's relative path compared as-is.
func gate(planRel string, porcelain string, extract func(string) string) []string {
	var dirty []string
	for line := range strings.SplitSeq(porcelain, "\n") {
		if line == "" {
			continue
		}
		filePath := extract(line)
		if strings.EqualFold(filePath, planRel) {
			continue
		}
		dirty = append(dirty, filePath)
	}
	return dirty
}
