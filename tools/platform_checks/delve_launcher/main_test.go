package main

import (
	"os"
	"testing"
)

func TestMissingDirectoryDoesNotWriteToWorkingDirectory(t *testing.T) {
	t.Chdir(t.TempDir())
	t.Setenv("NORMAL_GO_TRACE_DIR", "")
	if run() != 2 {
		t.Fatal("missing configuration passed")
	}
	if _, err := os.Stat("trace.json"); !os.IsNotExist(err) {
		t.Fatal("unexpected working-directory trace")
	}
}

func TestFramesRetainOnlyLocations(t *testing.T) {
	out := frames([]frame{{PC: 0x123, File: "client.go", Line: 7}})
	if len(out) != 1 || len(out[0]) != 4 || out[0]["pc"] != "0x123" || out[0]["function"] != "" {
		t.Fatal(out)
	}
}

func TestEmptyFramesRemainEmpty(t *testing.T) {
	if len(frames(nil)) != 0 {
		t.Fatal("unexpected frames")
	}
}

func TestBranchModeDoesNotChangeDefaultFunctions(t *testing.T) {
	if got := traceFunctions(false, false); len(got) != 1 || got[0] != "crypto/tls.(*Conn).Close" {
		t.Fatal(got)
	}
	got := traceFunctions(true, false)
	if len(got) != 3 || got[1] != "crypto/tls.(*Conn).closeNotify" || got[2] != "net.(*conn).Close" {
		t.Fatal(got)
	}
}

func TestNotificationOnlyDoesNotInstallPostNotificationMarker(t *testing.T) {
	got := traceFunctions(false, true)
	if len(got) != 1 || got[0] != "crypto/tls.(*Conn).closeNotify" {
		t.Fatal(got)
	}
	if len(traceFunctions(true, true)) != 0 {
		t.Fatal("conflicting modes accepted")
	}
}

func TestUnwindErrorIsRetainedWithoutVariables(t *testing.T) {
	out := frames([]frame{{Err: "synthetic unavailable frame"}})
	if out[0]["unwind_error"] != "synthetic unavailable frame" || len(out[0]) != 5 {
		t.Fatal(out)
	}
}

func TestWriteMarkersAreIsolatedAndExact(t *testing.T) {
	got := traceFunctions(false, false, true)
	if len(got) != 5 || got[4] != "crypto/tls/conn.go:954" || got[1] != "crypto/tls/conn.go:1035" || got[2] != "crypto/tls/conn.go:1037" || got[3] != "crypto/tls/conn.go:1478" {
		t.Fatal(got)
	}
	if traceFunctions(true, false, true) != nil || traceFunctions(false, true, true) != nil {
		t.Fatal("conflicting write mode")
	}
}
