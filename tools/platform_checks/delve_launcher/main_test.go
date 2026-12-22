package main

import (
	"encoding/json"
	"fmt"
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

type stubRPC struct {
	responses []string
	inputs    []map[string]any
	methods   []string
}

func (s *stubRPC) Call(method string, arg any, reply any) error {
	s.methods = append(s.methods, method)
	s.inputs = append(s.inputs, arg.(map[string]any))
	if len(s.responses) == 0 {
		return fmt.Errorf("unexpected extra RPC")
	}
	data := s.responses[0]
	s.responses = s.responses[1:]
	return json.Unmarshal([]byte(data), reply)
}

const locationReply = `{"Locations":[{"pc":12,"file":"main.go","line":208,"function":{"name":"main.main"}}]}`

func TestSnapshotPaginationAndMetadataOnlyContract(t *testing.T) {
	stub := &stubRPC{responses: []string{`{"Goroutines":[{"id":1}],"Nextg":64}`, locationReply, `{"Goroutines":[{"id":2}],"Nextg":-1}`, locationReply}}
	rows, err := snapshotGoroutines(stub)
	if err != nil || len(rows) != 2 {
		t.Fatal(rows, err)
	}
	if stub.inputs[2]["Start"] != 64 {
		t.Fatal(stub.inputs)
	}
	for i, method := range stub.methods {
		if method == "RPCServer.Stacktrace" {
			input := stub.inputs[i]
			if input["Full"] != false || input["Defers"] != false || input["Cfg"] != nil || input["Opts"] != 0 {
				t.Fatal(input)
			}
		}
	}
}
func TestSnapshotRejectsDuplicateGoroutineIDs(t *testing.T) {
	stub := &stubRPC{responses: []string{`{"Goroutines":[{"id":1},{"id":1}],"Nextg":-1}`, locationReply}}
	rows, err := snapshotGoroutines(stub)
	if err == nil || len(rows) != 1 {
		t.Fatal(rows, err)
	}
}
func TestSnapshotEmptyListIsIncomplete(t *testing.T) {
	if _, err := snapshotGoroutines(&stubRPC{responses: []string{`{"Goroutines":[],"Nextg":-1}`}}); err == nil {
		t.Fatal("empty snapshot passed")
	}
}
func TestSnapshotPaginationMustAdvance(t *testing.T) {
	if _, err := snapshotGoroutines(&stubRPC{responses: []string{`{"Goroutines":[],"Nextg":0}`}}); err == nil {
		t.Fatal("stalled pagination passed")
	}
}
func TestSnapshotUnwindErrorIsIncomplete(t *testing.T) {
	stub := &stubRPC{responses: []string{`{"Goroutines":[{"id":1}],"Nextg":-1}`, `{"Locations":[{"pc":1,"Err":"unavailable"}]}`}}
	rows, err := snapshotGoroutines(stub)
	if err == nil || len(rows) != 1 {
		t.Fatal(rows, err)
	}
}
func TestSnapshotRPCErrorRetainsPartialRow(t *testing.T) {
	stub := &stubRPC{responses: []string{`{"Goroutines":[{"id":1}],"Nextg":-1}`, `not JSON`}}
	rows, err := snapshotGoroutines(stub)
	if err == nil || len(rows) != 1 || rows[0]["error"] == nil {
		t.Fatal(rows, err)
	}
}
