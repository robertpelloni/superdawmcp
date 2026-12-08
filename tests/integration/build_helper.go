package integration

import (
	"os/exec"
	"testing"
	"time"
)

// buildServerBinary compiles the superdaw server binary to binPath, retrying a few
// times on transient toolchain failures.
//
// Why: these integration tests launch the real server as a subprocess, so they each
// run a nested `go build` of ../../cmd/superdaw. On this box that nested build
// intermittently dies with "exit status 143" (SIGTERM) under build-cache / process
// contention when the full suite is running. A short bounded retry turns that flaky
// infrastructure blip into a pass WITHOUT masking a real compile error: a genuine
// compile failure is deterministic and fails all attempts identically, then we
// surface the final error. A transient SIGTERM succeeds on a later attempt.
//
// The three call sites share this helper so the retry policy stays in one place.
func buildServerBinary(t *testing.T, binPath string) {
	t.Helper()
	const attempts = 3
	var out []byte
	var err error
	for attempt := 1; attempt <= attempts; attempt++ {
		cmd := exec.Command("go", "build", "-o", binPath, "../../cmd/superdaw")
		out, err = cmd.CombinedOutput()
		if err == nil {
			return
		}
		t.Logf("build attempt %d/%d failed: %v\nOutput: %s", attempt, attempts, err, string(out))
		time.Sleep(time.Duration(attempt) * 500 * time.Millisecond)
	}
	t.Fatalf("Failed to build %s after %d attempts: %v\nOutput: %s", binPath, attempts, err, string(out))
}
