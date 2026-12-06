package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"encoding/pem"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"strconv"
	"testing"
	"time"
)

const op = "0123456789abcdef0123456789abcdef"

// These catch invalid input reaching a socket and changing the body on replay.
func TestInputValidationAndVerbatimPayload(t *testing.T) {
	body := []byte("{\n  \"operation_id\":\"" + op + "\", \"message\":\"synthetic\"\n}\n")
	envelope := []byte(`{"payload_b64":"` + base64.StdEncoding.EncodeToString(body) + `"}`)
	got, err := decodePayload(envelope, op)
	if err != nil || !bytes.Equal(got, body) {
		t.Fatalf("verbatim payload: %q %v", got, err)
	}
	for _, bad := range [][]byte{[]byte(`{}`), []byte(`{"payload_b64":"%%%"}`), []byte(`{"payload_b64":"e30="}`), append(envelope, []byte(`{}`)...)} {
		if _, err := decodePayload(bad, op); err == nil {
			t.Fatalf("accepted invalid envelope %s", bad)
		}
	}
}

// Case-insensitive struct decoding must not let an ambiguous JSON member
// override the exact operation identity checked by the CLI.
func TestRejectAmbiguousOperationIdentity(t *testing.T) {
	for _, body := range []string{
		`{"Operation_ID":"` + op + `"}`,
		`{"operation_id":"wrong","Operation_ID":"` + op + `"}`,
		`{"Operation_ID":"wrong","operation_id":"` + op + `"}`,
		`{"operation_id":"` + op + `","operation_id":"` + op + `"}`,
	} {
		envelope := []byte(`{"payload_b64":"` + base64.StdEncoding.EncodeToString([]byte(body)) + `"}`)
		if _, err := decodePayload(envelope, op); err == nil {
			t.Errorf("accepted ambiguous identity %s", body)
		}
	}
}

// These catch an accidental retry in default/guarded or incorrect narrowing.
func TestProfilePlans(t *testing.T) {
	for _, tc := range []struct {
		profile string
		want    []string
	}{
		{"default", []string{"H,C"}}, {"retry", []string{"H,C", "H,C"}},
		{"narrow", []string{"H,C", "C"}}, {"guarded", []string{"H"}},
	} {
		got, err := profilePlan(tc.profile, "H,C")
		if err != nil || len(got) != len(tc.want) {
			t.Fatalf("%s: %v %v", tc.profile, got, err)
		}
		for i := range got {
			if got[i] != tc.want[i] {
				t.Fatalf("%s: %v", tc.profile, got)
			}
		}
	}
	for _, bad := range []string{"", "H,H", "X", "C,H", "H,C,X"} {
		if _, err := profilePlan("default", bad); err == nil {
			t.Fatalf("accepted groups %q", bad)
		}
	}
	if _, err := profilePlan("unknown", "H"); err == nil {
		t.Fatal("accepted unknown profile")
	}
}

func TestRetryDecision(t *testing.T) {
	for _, tc := range []struct {
		status  int
		failure string
		want    bool
	}{
		{200, "", false}, {400, "", false}, {503, "", true}, {0, "EOF", true},
	} {
		if retryable(tc.status, tc.failure) != tc.want {
			t.Fatalf("decision: %+v", tc)
		}
	}
}

func localServer(t *testing.T, group tls.CurveID, handler http.HandlerFunc) (*httptest.Server, *x509.CertPool, int) {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), DNSNames: []string{"localhost"}, NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour), KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}}
	der, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	if err != nil {
		t.Fatal(err)
	}
	cert, err := x509.ParseCertificate(der)
	if err != nil {
		t.Fatal(err)
	}
	roots := x509.NewCertPool()
	roots.AddCert(cert)
	srv := httptest.NewUnstartedServer(handler)
	srv.TLS = &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}}, MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13, CurvePreferences: []tls.CurveID{group}}
	srv.StartTLS()
	t.Cleanup(srv.Close)
	_, portText, _ := net.SplitHostPort(srv.Listener.Addr().String())
	port, _ := strconv.Atoi(portText)
	return srv, roots, port
}

// A mutation to GET/path/body, verification, or group configuration breaks these.
func TestSingleTransactionGroupsAndExactBody(t *testing.T) {
	for _, tc := range []struct {
		code  string
		group tls.CurveID
		want  string
	}{{"H", tls.X25519MLKEM768, "X25519MLKEM768"}, {"C", tls.X25519, "X25519"}} {
		t.Run(tc.code, func(t *testing.T) {
			body := []byte(`{"operation_id":"` + op + `", "message":"synthetic"}`)
			received := make(chan []byte, 1)
			_, roots, port := localServer(t, tc.group, func(w http.ResponseWriter, r *http.Request) {
				raw, _ := io.ReadAll(r.Body)
				if r.Method != "POST" || r.URL.Path != "/operations/"+op || r.Header.Get("Content-Type") != "application/json" || !r.Close {
					t.Error("incorrect HTTP request")
				}
				received <- raw
				w.Write([]byte(`{"ok":true}`))
			})
			got := requestOnce(requestOptions{port, roots, time.Second, op, body}, tc.code, 1)
			if got.Status != 200 || got.Error != "" || len(got.Connections) != 1 {
				t.Fatalf("attempt %+v", got)
			}
			conn := got.Connections[0]
			if conn.SelectedGroup == nil || *conn.SelectedGroup != tc.want || conn.TLSVersion != tls.VersionTLS13 {
				t.Fatalf("TLS metadata %+v", conn)
			}
			if got.StartedAt == "" || got.FinishedAt == "" || conn.LocalAddress == "" {
				t.Fatal("missing trace")
			}
			if !bytes.Equal(<-received, body) {
				t.Fatal("body bytes changed")
			}
		})
	}
}

func TestUntrustedCertificateSendsNoBody(t *testing.T) {
	received := make(chan bool, 1)
	_, _, port := localServer(t, tls.X25519, func(w http.ResponseWriter, r *http.Request) { received <- true })
	got := requestOnce(requestOptions{port, x509.NewCertPool(), time.Second, op, []byte(`{}`)}, "C", 1)
	if got.Error == "" || got.Status != 0 {
		t.Fatalf("untrusted accepted %+v", got)
	}
	select {
	case <-received:
		t.Fatal("body reached untrusted peer")
	default:
	}
	if len(got.Connections) != 1 || got.Connections[0].SelectedGroup != nil {
		t.Fatalf("fabricated selected group %+v", got)
	}
}

func TestStalledPeerIsBounded(t *testing.T) {
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	done := make(chan struct{})
	defer close(done)
	go func() {
		c, e := listener.Accept()
		if e == nil {
			defer c.Close()
			<-done
		}
	}()
	port := listener.Addr().(*net.TCPAddr).Port
	started := time.Now()
	got := requestOnce(requestOptions{port, x509.NewCertPool(), 100 * time.Millisecond, op, []byte(`{}`)}, "C", 1)
	if got.Error == "" || time.Since(started) > 2*time.Second {
		t.Fatalf("unbounded or successful %+v", got)
	}
}

func TestCLIValidationAndVersion(t *testing.T) {
	for _, args := range [][]string{{}, {"--port", "0"}, {"--port", "65536"}, {"--timeout-ms", "0"}, {"--unknown"}} {
		var out bytes.Buffer
		if run(args, bytes.NewBufferString(`{}`), &out) != 2 {
			t.Fatalf("accepted argv %v", args)
		}
		if !json.Valid(out.Bytes()) {
			t.Fatalf("not JSON: %s", out.Bytes())
		}
	}
	var out bytes.Buffer
	if run([]string{"--version"}, bytes.NewReader(nil), &out) != 0 || !bytes.Contains(out.Bytes(), []byte(`"go_version"`)) {
		t.Fatalf("version %s", out.Bytes())
	}
}

func TestCLISingleTransaction(t *testing.T) {
	server, _, port := localServer(t, tls.X25519, func(w http.ResponseWriter, r *http.Request) { w.Write([]byte(`{"ok":true}`)) })
	ca := t.TempDir() + "/ca.pem"
	if err := os.WriteFile(ca, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: server.TLS.Certificates[0].Certificate[0]}), 0600); err != nil {
		t.Fatal(err)
	}
	body := []byte(`{"operation_id":"` + op + `"}`)
	envelope := `{"payload_b64":"` + base64.StdEncoding.EncodeToString(body) + `"}`
	var out bytes.Buffer
	code := run([]string{"--port", strconv.Itoa(port), "--operation", op, "--ca", ca, "--groups", "C", "--profile", "default"}, bytes.NewBufferString(envelope), &out)
	if code != 0 {
		t.Fatalf("CLI code=%d: %s", code, out.Bytes())
	}
	var result struct {
		Attempts []attemptRecord `json:"attempts"`
	}
	if err := json.Unmarshal(out.Bytes(), &result); err != nil {
		t.Fatal(err)
	}
	if len(result.Attempts) != 1 || result.Attempts[0].Status != 200 {
		t.Fatalf("CLI output %s", out.Bytes())
	}
}
