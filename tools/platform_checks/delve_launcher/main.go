// Diagnostic launcher only. The existing client is executed, never rebuilt here.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/rpc/jsonrpc"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

type frame struct {
	PC       uint64 `json:"pc"`
	File     string `json:"file"`
	Line     int    `json:"line"`
	Function *struct {
		Name string `json:"name"`
	} `json:"function"`
	Err string
}
type thread struct {
	ID  int   `json:"id"`
	GID int64 `json:"goroutineID"`
	BP  *struct {
		ID    int  `json:"id"`
		Trace bool `json:"continue"`
	} `json:"breakPoint"`
	Info *struct {
		Stack []frame `json:"stacktrace"`
	} `json:"breakPointInfo"`
}
type state struct {
	Pid        int
	Exited     bool `json:"exited"`
	ExitStatus int  `json:"exitStatus"`
	Threads    []thread
}

func frames(in []frame) []map[string]any {
	out := []map[string]any{}
	for _, f := range in {
		name := ""
		if f.Function != nil {
			name = f.Function.Name
		}
		row := map[string]any{"pc": fmt.Sprintf("0x%x", f.PC), "function": name, "file": f.File, "line": f.Line}
		if f.Err != "" {
			row["unwind_error"] = f.Err
		}
		out = append(out, row)
	}
	return out
}

type rpcCaller interface{ Call(string, any, any) error }
type goroutinePage struct {
	Goroutines []struct {
		ID int64 `json:"id"`
	}
	Nextg         int
	TooManyGroups bool
}

// Snapshot only execution metadata. Never request arguments, locals or defers.
func snapshotGoroutines(client rpcCaller) ([]map[string]any, error) {
	rows := []map[string]any{}
	seen := map[int64]bool{}
	start := 0
	incomplete := false
	for page := 0; page < 4; page++ {
		var list goroutinePage
		if err := client.Call("RPCServer.ListGoroutines", map[string]any{"Start": start, "Count": 64}, &list); err != nil {
			return rows, err
		}
		if list.TooManyGroups {
			return rows, fmt.Errorf("goroutine listing truncated")
		}
		for _, g := range list.Goroutines {
			if g.ID <= 0 || seen[g.ID] {
				return rows, fmt.Errorf("invalid/duplicate goroutine identity")
			}
			seen[g.ID] = true
			var stack struct{ Locations []frame }
			row := map[string]any{"goroutine_id": g.ID}
			err := client.Call("RPCServer.Stacktrace", map[string]any{"Id": g.ID, "Depth": 40, "Full": false, "Defers": false, "Opts": 0, "Cfg": nil}, &stack)
			if err != nil {
				row["error"] = err.Error()
				incomplete = true
			}
			row["frames"] = frames(stack.Locations)
			if len(stack.Locations) == 0 {
				incomplete = true
			}
			for _, f := range stack.Locations {
				if f.Err != "" {
					incomplete = true
				}
			}
			rows = append(rows, row)
		}
		if list.Nextg < 0 {
			if incomplete || len(rows) == 0 {
				return rows, fmt.Errorf("goroutine stacks incomplete")
			}
			return rows, nil
		}
		if list.Nextg <= start {
			return rows, fmt.Errorf("goroutine pagination did not advance")
		}
		start = list.Nextg
	}
	return rows, fmt.Errorf("goroutine listing exceeded four pages")
}

func traceFunctions(branches bool, notificationOnly bool, writeMode ...bool) []string {
	writes := len(writeMode) > 0 && writeMode[0]
	if (branches && notificationOnly) || (writes && (branches || notificationOnly)) {
		return nil
	}
	if writes {
		return []string{"crypto/tls.(*Conn).closeNotify", "crypto/tls/conn.go:1035", "crypto/tls/conn.go:1037", "crypto/tls/conn.go:1478", "crypto/tls/conn.go:954"}
	}
	if notificationOnly {
		return []string{"crypto/tls.(*Conn).closeNotify"}
	}
	functions := []string{"crypto/tls.(*Conn).Close"}
	if branches {
		functions = append(functions, "crypto/tls.(*Conn).closeNotify", "net.(*conn).Close")
	}
	return functions
}

func run() int {
	dir, target, dlv := os.Getenv("NORMAL_GO_TRACE_DIR"), os.Getenv("NORMAL_GO_TARGET"), os.Getenv("NORMAL_GO_DLV")
	if dir == "" {
		fmt.Fprintln(os.Stderr, "missing diagnostic trace directory")
		return 2
	}
	record := map[string]any{"exit_observed": false, "target_argv": append([]string{target}, os.Args[1:]...), "stacks": []any{}}
	fail := func(err error) int { record["error"] = err.Error(); return 2 }
	defer func() {
		b, e := json.MarshalIndent(record, "", "  ")
		if e == nil {
			_ = os.WriteFile(filepath.Join(dir, "trace.json"), append(b, '\n'), 0600)
		}
	}()
	if dir == "" || target == "" || dlv == "" {
		return fail(fmt.Errorf("missing diagnostic launcher configuration"))
	}
	input, err := io.ReadAll(io.LimitReader(os.Stdin, 32769))
	if err != nil {
		return fail(err)
	}
	if len(input) > 32768 {
		return fail(fmt.Errorf("diagnostic envelope exceeds bound"))
	}
	if err = os.WriteFile(filepath.Join(dir, "stdin.bin"), input, 0600); err != nil {
		return fail(err)
	}
	outPath, errPath := filepath.Join(dir, "stdout.bin"), filepath.Join(dir, "stderr.bin")
	ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
	defer cancel()
	args := []string{"exec", target, "--headless", "--listen=127.0.0.1:0", "--api-version=2", "--redirect=stdin:" + filepath.Join(dir, "stdin.bin"), "--redirect=stdout:" + outPath, "--redirect=stderr:" + errPath, "--"}
	args = append(args, os.Args[1:]...)
	cmd := exec.CommandContext(ctx, dlv, args...)
	logPath := filepath.Join(dir, "debugger.log")
	log, err := os.Create(logPath)
	if err != nil {
		return fail(err)
	}
	defer log.Close()
	cmd.Stdout = log
	cmd.Stderr = log
	if err = cmd.Start(); err != nil {
		return fail(err)
	}
	defer func() {
		cleanup := exec.Command("taskkill", "/PID", fmt.Sprint(cmd.Process.Pid), "/T", "/F")
		_ = cleanup.Run()
		_ = cmd.Wait()
	}()
	var conn net.Conn
	deadline := time.Now().Add(15 * time.Second)
	for time.Now().Before(deadline) {
		data, _ := os.ReadFile(logPath)
		for _, line := range strings.Split(string(data), "\n") {
			const prefix = "API server listening at: "
			if strings.HasPrefix(line, prefix) {
				address := strings.TrimSpace(strings.TrimPrefix(line, prefix))
				host, _, e := net.SplitHostPort(address)
				if e != nil || host != "127.0.0.1" {
					return fail(fmt.Errorf("debugger address is not loopback"))
				}
				conn, err = net.DialTimeout("tcp", address, time.Second)
				break
			}
		}
		if conn != nil {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if conn == nil {
		return fail(fmt.Errorf("debugger listener unavailable: %v", err))
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(15 * time.Second))
	client := jsonrpc.NewClient(conn)
	defer func() {
		_ = conn.SetDeadline(time.Now().Add(time.Second))
		var ignored any
		_ = client.Call("RPCServer.Detach", map[string]any{"Kill": true}, &ignored)
	}()
	var version any
	if err = client.Call("RPCServer.SetApiVersion", map[string]any{"APIVersion": 2}, &version); err != nil {
		return fail(err)
	}
	exitSnapshot := os.Getenv("NORMAL_GO_TRACE_EXIT") == "1"
	functions := traceFunctions(os.Getenv("NORMAL_GO_TRACE_BRANCH") == "1", os.Getenv("NORMAL_GO_TRACE_NOTIFY_ONLY") == "1", os.Getenv("NORMAL_GO_TRACE_WRITE") == "1")
	if len(functions) == 0 {
		return fail(fmt.Errorf("conflicting trace modes"))
	}
	if exitSnapshot {
		if os.Getenv("NORMAL_GO_TRACE_BRANCH") == "1" || os.Getenv("NORMAL_GO_TRACE_NOTIFY_ONLY") == "1" || os.Getenv("NORMAL_GO_TRACE_WRITE") == "1" {
			return fail(fmt.Errorf("conflicting exit snapshot mode"))
		}
		functions = []string{"os.Exit"}
	}
	record["trace_functions"] = functions
	installed := map[int]string{}
	locations := map[int]any{}
	tlsSource := ""
	for index, function := range functions {
		var breakpoint struct {
			Breakpoint struct {
				ID    int      `json:"id"`
				File  string   `json:"file"`
				Line  int      `json:"line"`
				Addrs []uint64 `json:"addrs"`
			}
		}
		spec := map[string]any{"Breakpoint": map[string]any{"name": fmt.Sprintf("NormalClose%d", index+1), "functionName": function, "continue": true, "goroutine": true, "stacktrace": 30, "LoadArgs": nil, "LoadLocals": nil}}
		if strings.HasPrefix(function, "crypto/tls/conn.go:") {
			var line int
			if _, err = fmt.Sscanf(function, "crypto/tls/conn.go:%d", &line); err != nil {
				return fail(err)
			}
			bp := spec["Breakpoint"].(map[string]any)
			delete(bp, "functionName")
			if tlsSource == "" {
				return fail(fmt.Errorf("notification source path unresolved"))
			}
			bp["file"], bp["line"] = tlsSource, line
		}
		if err = client.Call("RPCServer.CreateBreakpoint", spec, &breakpoint); err != nil {
			return fail(err)
		}
		if breakpoint.Breakpoint.ID <= 0 || len(breakpoint.Breakpoint.Addrs) == 0 {
			return fail(fmt.Errorf("tracepoint has no resolved addresses: %s", function))
		}
		if strings.HasPrefix(function, "crypto/tls/conn.go:") && fmt.Sprintf("crypto/tls/conn.go:%d", breakpoint.Breakpoint.Line) != function {
			return fail(fmt.Errorf("line marker moved: %s", function))
		}
		if function == "crypto/tls.(*Conn).closeNotify" {
			tlsSource = breakpoint.Breakpoint.File
			if !strings.HasSuffix(strings.ReplaceAll(tlsSource, "\\", "/"), "/crypto/tls/conn.go") {
				return fail(fmt.Errorf("unexpected notification source path"))
			}
		}
		installed[breakpoint.Breakpoint.ID] = function
		locations[breakpoint.Breakpoint.ID] = breakpoint.Breakpoint
	}
	record["installed_tracepoints"] = installed
	record["resolved_tracepoints"] = locations
	stacks := []map[string]any{}
	limit := 16
	if os.Getenv("NORMAL_GO_TRACE_WRITE") == "1" {
		limit = 64
	}
	for count := 0; count < limit; count++ {
		var response struct{ State state }
		if err = client.Call("RPCServer.Command", map[string]any{"Name": "continue"}, &response); err != nil {
			return fail(err)
		}
		s := response.State
		record["target_pid"] = s.Pid
		if s.Exited {
			record["exit_observed"] = true
			record["exit_status"] = s.ExitStatus
			record["stacks"] = stacks
			for _, stream := range []struct {
				path string
				out  *os.File
			}{{outPath, os.Stdout}, {errPath, os.Stderr}} {
				file, e := os.Open(stream.path)
				if e != nil {
					return fail(e)
				}
				_, e = io.Copy(stream.out, file)
				_ = file.Close()
				if e != nil {
					return fail(e)
				}
			}
			return s.ExitStatus
		}
		found := false
		for _, t := range s.Threads {
			if t.BP != nil && t.BP.Trace && t.Info != nil {
				function, known := installed[t.BP.ID]
				if !known {
					return fail(fmt.Errorf("unregistered tracepoint %d", t.BP.ID))
				}
				if exitSnapshot && function == "os.Exit" {
					rows, snapshotErr := snapshotGoroutines(client)
					record["exit_goroutines"] = rows
					record["snapshot_complete"] = snapshotErr == nil
					if snapshotErr != nil {
						record["snapshot_error"] = snapshotErr.Error()
					}
				}
				stacks = append(stacks, map[string]any{"thread_id": t.ID, "goroutine_id": t.GID, "frames": frames(t.Info.Stack), "trace_function": function, "stop_index": count, "observed_utc_ns": fmt.Sprint(time.Now().UnixNano())})
				found = true
			}
		}
		record["stacks"] = stacks
		if !found {
			return fail(fmt.Errorf("unexpected debugger stop; no normal-close tracepoint"))
		}
	}
	return fail(fmt.Errorf("tracepoint population exceeds diagnostic bound"))
}

func main() { os.Exit(run()) }
