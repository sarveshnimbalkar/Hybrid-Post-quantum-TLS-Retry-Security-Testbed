package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"io"
	"net"
	"net/http"
	"os"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type requestOptions struct {
	port      int
	roots     *x509.CertPool
	timeout   time.Duration
	operation string
	payload   []byte
}
type connectionRecord struct {
	StartedAt     string  `json:"started_at"`
	FinishedAt    string  `json:"finished_at"`
	LocalAddress  string  `json:"local_address,omitempty"`
	RemoteAddress string  `json:"remote_address,omitempty"`
	SelectedGroup *string `json:"selected_group"`
	TLSVersion    uint16  `json:"tls_version,omitempty"`
	Error         string  `json:"error,omitempty"`
}
type attemptRecord struct {
	Ordinal          int                `json:"ordinal"`
	ConfiguredGroups string             `json:"configured_groups"`
	StartedAt        string             `json:"started_at"`
	FinishedAt       string             `json:"finished_at"`
	Status           int                `json:"status"`
	Error            string             `json:"error,omitempty"`
	ResponseB64      string             `json:"response_b64"`
	Connections      []connectionRecord `json:"connections"`
}

// normalShutdownConn preserves the TLS connection type seen by net/http.
// The callback is installed only for the ordinary default-profile cleanup.
type normalShutdownConn struct {
	net.Conn
	beforeClose func() error
	once        sync.Once
	closeErr    error
}

func (c *normalShutdownConn) Close() error {
	c.once.Do(func() {
		var finishErr error
		if c.beforeClose != nil {
			finishErr = c.beforeClose()
		}
		c.closeErr = c.Conn.Close()
		if c.closeErr == nil {
			c.closeErr = finishErr
		}
	})
	return c.closeErr
}

type normalShutdownPeer interface {
	CloseWrite() error
	Read([]byte) (int, error)
}

// Read through TLS before releasing the socket, rather than discarding raw data.
// The existing read deadline bounds peer waiting; no new wait budget is added.
// Go also maps record-boundary TCP EOF to io.EOF: this is not an alert receipt.
func finishNormalTLS(peer normalShutdownPeer, closeWrite func() error, readTCP func([]byte) (int, error)) error {
	if err := peer.CloseWrite(); err != nil {
		return err
	}
	if err := closeWrite(); err != nil {
		return err
	}
	if err := requireShutdownEOF(peer.Read, "TLS"); err != nil {
		return err
	}
	// Finish the TCP receive half as well: TLS EOF can precede the peer's FIN.
	return requireShutdownEOF(readTCP, "TCP")
}

func requireShutdownEOF(read func([]byte) (int, error), layer string) error {
	var b [1]byte
	n, err := read(b[:])
	if n != 0 {
		return errors.New("unexpected data during " + layer + " shutdown")
	}
	if err == io.EOF {
		return nil
	}
	if err == nil {
		return io.ErrNoProgress
	}
	return err
}

func requestOnce(opts requestOptions, groups string, ordinal int, normalCleanup ...bool) attemptRecord {
	record := attemptRecord{Ordinal: ordinal, ConfiguredGroups: groups, StartedAt: stamp(), Connections: []connectionRecord{}}
	ctx, cancel := context.WithTimeout(context.Background(), opts.timeout)
	defer cancel()
	var mu sync.Mutex
	connections := []connectionRecord{}
	cleanups := []*normalShutdownConn{}
	orderly := len(normalCleanup) > 0 && normalCleanup[0]
	curves := []tls.CurveID{}
	for _, g := range strings.Split(groups, ",") {
		if g == "H" {
			curves = append(curves, tls.X25519MLKEM768)
		} else {
			curves = append(curves, tls.X25519)
		}
	}
	config := &tls.Config{RootCAs: opts.roots, ServerName: "localhost", MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13, CurvePreferences: curves, NextProtos: []string{"http/1.1"}}
	transport := &http.Transport{Proxy: nil, DisableKeepAlives: true, ForceAttemptHTTP2: false, TLSClientConfig: config, MaxResponseHeaderBytes: 16384}
	// Transport still implements HTTP. This hook pins the network destination and
	// records every actual socket/TLS call rather than inferring calls from Do().
	transport.DialTLSContext = func(dialCtx context.Context, network, addr string) (net.Conn, error) {
		row := connectionRecord{StartedAt: stamp()}
		mu.Lock()
		index := len(connections)
		connections = append(connections, row)
		mu.Unlock()
		raw, err := (&net.Dialer{Timeout: opts.timeout}).DialContext(dialCtx, "tcp4", net.JoinHostPort("127.0.0.1", strconv.Itoa(opts.port)))
		if err == nil {
			row.LocalAddress = raw.LocalAddr().String()
			row.RemoteAddress = raw.RemoteAddr().String()
			_ = raw.SetDeadline(time.Now().Add(opts.timeout))
			wire := raw
			var cleanup *normalShutdownConn
			var ready atomic.Bool
			if orderly {
				cleanup = &normalShutdownConn{Conn: raw}
				wire = cleanup
			}
			secured := tls.Client(wire, config.Clone())
			if cleanup != nil {
				cleanup.beforeClose = func() error {
					// Failed/canceled handshakes must release the socket without waiting.
					if !ready.Load() || ctx.Err() != nil {
						return nil
					}
					return finishNormalTLS(secured, func() error {
						return raw.(*net.TCPConn).CloseWrite() // DialContext above always uses tcp4.
					}, raw.Read)
				}
			}
			err = secured.HandshakeContext(dialCtx)
			if err == nil {
				ready.Store(true)
				state := secured.ConnectionState()
				group := state.CurveID.String()
				row.SelectedGroup = &group
				row.TLSVersion = state.Version
				row.FinishedAt = stamp()
				mu.Lock()
				connections[index] = row
				if cleanup != nil {
					cleanups = append(cleanups, cleanup)
				}
				mu.Unlock()
				return secured, nil
			}
			raw.Close()
		}
		row.Error = err.Error()
		row.FinishedAt = stamp()
		mu.Lock()
		connections[index] = row
		mu.Unlock()
		return nil, err
	}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	endpoint := "https://localhost:" + strconv.Itoa(opts.port) + "/operations/" + opts.operation
	req, err := http.NewRequestWithContext(ctx, "POST", endpoint, bytes.NewReader(opts.payload))
	if err == nil {
		req.Close = true
		req.Header.Set("Content-Type", "application/json")
		// POST remains non-idempotent: no idempotency-key header is supplied.
		var response *http.Response
		response, err = client.Do(req)
		if response != nil {
			record.Status = response.StatusCode
			body, readErr := io.ReadAll(io.LimitReader(response.Body, 65537))
			response.Body.Close()
			if len(body) > 65536 {
				readErr = errors.New("response body exceeds limit")
			}
			if readErr != nil {
				err = readErr
			} else {
				record.ResponseB64 = base64.StdEncoding.EncodeToString(body)
			}
		}
	}
	if err != nil {
		record.Error = err.Error()
	}
	// Complete normal-profile teardown synchronously before emitting its record.
	// The HTTP error/JSON contract is unchanged: net/http owns close errors, while
	// the independent strict endpoint check continues to reject failed shutdowns.
	mu.Lock()
	pending := append([]*normalShutdownConn(nil), cleanups...)
	mu.Unlock()
	for _, cleanup := range pending {
		_ = cleanup.Close()
	}
	record.FinishedAt = stamp()
	mu.Lock()
	record.Connections = append(record.Connections, connections...)
	mu.Unlock()
	return record
}
func stamp() string { return time.Now().UTC().Format(time.RFC3339Nano) }
func run(args []string, input io.Reader, output io.Writer) int {
	emitError := func(err error) int {
		json.NewEncoder(output).Encode(map[string]any{"schema": "go-client/v3", "error": err.Error(), "attempts": []attemptRecord{}})
		return 2
	}
	flags := flag.NewFlagSet("pqc-go-client", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	port := flags.Int("port", 0, "loopback port")
	ca := flags.String("ca", "", "trusted PEM CA")
	operation := flags.String("operation", "", "operation hex ID")
	groups := flags.String("groups", "H,C", "supported group set")
	profile := flags.String("profile", "default", "explicit wrapper profile")
	timeout := flags.Int("timeout-ms", 3000, "per-request deadline")
	version := flags.Bool("version", false, "version only")
	if err := flags.Parse(args); err != nil {
		return emitError(err)
	}
	if flags.NArg() != 0 {
		return emitError(errors.New("unexpected positional arguments"))
	}
	if *version {
		json.NewEncoder(output).Encode(map[string]any{"go_version": runtime.Version(), "tls_stack": "Go crypto/tls", "groups": []string{"X25519MLKEM768", "X25519"}, "scope": "compiled capability constants only, not a wire probe"})
		return 0
	}
	if *port < 1 || *port > 65535 || *timeout < 1 || *timeout > 10000 {
		return emitError(errors.New("invalid port or timeout (1..10000 ms)"))
	}
	plan, err := profilePlan(*profile, *groups)
	if err != nil {
		return emitError(err)
	}
	raw, err := io.ReadAll(io.LimitReader(input, 20001))
	if err != nil {
		return emitError(err)
	}
	if len(raw) > 20000 {
		return emitError(errors.New("input envelope exceeds limit"))
	}
	payload, err := decodePayload(raw, *operation)
	if err != nil {
		return emitError(err)
	}
	caBytes, err := os.ReadFile(*ca)
	if err != nil {
		return emitError(err)
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(caBytes) {
		return emitError(errors.New("CA file has no certificates"))
	}
	opts := requestOptions{*port, roots, time.Duration(*timeout) * time.Millisecond, *operation, payload}
	attempts := []attemptRecord{}
	for i, offer := range plan {
		attempt := requestOnce(opts, offer, i+1, *profile == "default")
		attempts = append(attempts, attempt)
		if !retryable(attempt.Status, attempt.Error) {
			break
		}
	}
	hash := sha256.Sum256(payload)
	result := map[string]any{"schema": "go-client/v3", "go_version": runtime.Version(), "tls_stack": "Go crypto/tls + net/http", "profile": *profile, "operation_id": *operation, "payload_sha256": hex.EncodeToString(hash[:]), "attempts": attempts, "policy_origin": "explicit application wrapper; not native automatic retry"}
	if err := json.NewEncoder(output).Encode(result); err != nil {
		return 2
	}
	last := attempts[len(attempts)-1]
	if last.Error == "" && last.Status >= 200 && last.Status < 300 {
		return 0
	}
	return 1
}
func main() { os.Exit(run(os.Args[1:], os.Stdin, os.Stdout)) }

func decodePayload(raw []byte, operation string) ([]byte, error) {
	if !regexp.MustCompile(`^[a-f0-9]{32}$`).MatchString(operation) {
		return nil, errors.New("invalid operation ID")
	}
	var envelope struct {
		PayloadB64 string `json:"payload_b64"`
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	if err := d.Decode(&envelope); err != nil {
		return nil, err
	}
	if d.Decode(new(any)) != io.EOF {
		return nil, errors.New("trailing envelope data")
	}
	payload, err := base64.StdEncoding.Strict().DecodeString(envelope.PayloadB64)
	if err != nil || len(payload) == 0 || len(payload) > 8192 {
		return nil, errors.New("invalid payload base64 or size")
	}
	// Decode members explicitly: encoding/json struct matching ignores case and
	// map decoding discards duplicate keys. Neither proves one exact identity.
	body := json.NewDecoder(bytes.NewReader(payload))
	start, err := body.Token()
	if err != nil || start != json.Delim('{') {
		return nil, errors.New("payload must be a JSON object")
	}
	found := false
	for body.More() {
		member, err := body.Token()
		if err != nil {
			return nil, err
		}
		key, ok := member.(string)
		if !ok {
			return nil, errors.New("invalid payload member")
		}
		var value json.RawMessage
		if err := body.Decode(&value); err != nil {
			return nil, err
		}
		if strings.EqualFold(key, "operation_id") {
			if key != "operation_id" || found {
				return nil, errors.New("ambiguous payload operation ID")
			}
			var identity string
			if json.Unmarshal(value, &identity) != nil || identity != operation {
				return nil, errors.New("payload operation ID mismatch")
			}
			found = true
		}
	}
	end, err := body.Token()
	if err != nil || end != json.Delim('}') || body.Decode(new(any)) != io.EOF || !found {
		return nil, errors.New("payload operation ID mismatch")
	}
	return payload, nil
}
func profilePlan(profile, groups string) ([]string, error) {
	if groups != "H" && groups != "C" && groups != "H,C" {
		return nil, errors.New("groups must be H, C or H,C")
	}
	switch profile {
	case "default":
		return []string{groups}, nil
	case "retry":
		return []string{groups, groups}, nil
	case "narrow":
		return []string{groups, "C"}, nil
	case "guarded":
		return []string{"H"}, nil
	}
	return nil, errors.New("unknown profile")
}
func retryable(status int, failure string) bool { return failure != "" || status == 503 }
