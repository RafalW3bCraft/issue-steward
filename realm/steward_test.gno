package issuesteward

import (
	"strings"
	"testing"
)

func TestQueuePagination(t *testing.T) {
	oldRepo, oldEntries, oldPath := repo, entries, webPath
	defer func() { repo, entries, webPath = oldRepo, oldEntries, oldPath }()
	repo = "demo/project"
	webPath = "/r/demo/issuesteward"
	for _, size := range []int{0, 1, 19, 20, 21, 40} {
		entries = make([]proposal, size)
		first := Render("")
		if size > 0 && (!strings.Contains(Render("p/1"), "[All proposals]("+webPath+")") || (size <= 20 && !strings.Contains(first, "[Proposal 1]("+webPath+":p/1)"))) {
			t.Fatal("proposal navigation must include the deployed realm path")
		}
		if strings.Contains(first, "[Older proposals]("+webPath+":page/1)") != (size > 20) {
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
