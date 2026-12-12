package issuesteward

import (
	"strings"
	"testing"
)

func TestQueuePagination(t *testing.T) {
	oldRepo, oldEntries := repo, entries
	defer func() { repo, entries = oldRepo, oldEntries }()
	repo = "demo/project"
	for _, size := range []int{0, 1, 19, 20, 21, 40} {
		entries = make([]proposal, size)
		first := Render("")
		if strings.Contains(first, "[Older proposals]") != (size > 20) {
			t.Fatalf("incorrect navigation for %d proposals", size)
		}
		second := Render("page/1")
		if size <= 20 && !strings.Contains(second, "Unknown page.") {
			t.Fatalf("empty second page accepted for %d proposals", size)
		}
		if size > 20 && (!strings.Contains(second, "[Proposal 1]") || strings.Contains(second, "[Proposal 21]")) {
			t.Fatalf("incorrect second page for %d proposals", size)
		}
		if !strings.Contains(Render("page/2"), "Unknown page.") {
			t.Fatalf("empty third page accepted for %d proposals", size)
		}
	}
}
