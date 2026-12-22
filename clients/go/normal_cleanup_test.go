package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"io"
	"math/big"
	"net"
	"reflect"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

type eofObservedTLS struct {
	*tls.Conn
	eof *atomic.Bool
}

func (c eofObservedTLS) Read(p []byte) (int, error) {
	n, err := c.Conn.Read(p)
	if err == io.EOF {
		c.eof.Store(true)
	}
	return n, err
}

type observedPhysicalClose struct {
	net.Conn
	observed *atomic.Bool
	before   *atomic.Bool
}

func (c observedPhysicalClose) Close() error {
	c.before.Store(c.observed.Load())
	return c.Conn.Close()
}

// Both peers perform ordinary TLS 1.3 shutdown; no injected alerts or faults.
func TestNormalCleanupWaitsForTLSEOFBeforePhysicalClose(t *testing.T) {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), DNSNames: []string{"localhost"},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour),
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}}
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
	groups := []tls.CurveID{tls.X25519MLKEM768, tls.X25519}
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	serverDone := make(chan error, 1)
	go func() {
		raw, e := listener.Accept()
		if e != nil {
			serverDone <- e
			return
		}
		defer raw.Close()
		_ = raw.SetDeadline(time.Now().Add(3 * time.Second))
		secured := tls.Server(raw, &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}},
			MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13, CurvePreferences: groups})
		if e = secured.Handshake(); e == nil {
			_, e = io.Copy(io.Discard, secured)
			if e == nil {
				e = secured.CloseWrite()
			}
		}
		_ = secured.Close()
		serverDone <- e
	}()
	raw, err := net.Dial("tcp4", listener.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer raw.Close()
	_ = raw.SetDeadline(time.Now().Add(3 * time.Second))
	var observed, before atomic.Bool
	wire := &normalShutdownConn{Conn: observedPhysicalClose{raw, &observed, &before}}
	secured := tls.Client(wire, &tls.Config{RootCAs: roots, ServerName: "localhost", MinVersion: tls.VersionTLS13,
		MaxVersion: tls.VersionTLS13, CurvePreferences: groups})
	if err = secured.Handshake(); err != nil {
		t.Fatal(err)
	}
	peer := eofObservedTLS{secured, &observed}
	wire.beforeClose = func() error {
		return finishNormalTLS(peer, raw.(*net.TCPConn).CloseWrite, raw.Read)
	}
	if err = secured.Close(); err != nil {
		t.Fatal(err)
	}
	if !before.Load() {
		t.Error("physical socket close preceded TLS reader EOF")
	}
	if err = wire.Close(); err != nil {
		t.Fatal(err)
	}
	if e := <-serverDone; e != nil {
		t.Error(e)
	}
}

type cleanupPeer struct {
	events    *[]string
	readErr   error
	n         int
	notifyErr error
}

func (p cleanupPeer) CloseWrite() error {
	*p.events = append(*p.events, "tls-notify")
	return p.notifyErr
}
func (p cleanupPeer) Read([]byte) (int, error) {
	*p.events = append(*p.events, "tls-read")
	return p.n, p.readErr
}

type cleanupRaw struct {
	net.Conn
	closes *atomic.Int32
}

func (c cleanupRaw) Close() error { c.closes.Add(1); return nil }

func TestNormalCleanupProtocolOrder(t *testing.T) {
	events := []string{}
	peer := cleanupPeer{events: &events, readErr: io.EOF}
	if err := finishNormalTLS(peer, func() error { events = append(events, "tcp-fin"); return nil }, func([]byte) (int, error) { events = append(events, "tcp-read"); return 0, io.EOF }); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(events, []string{"tls-notify", "tcp-fin", "tls-read", "tcp-read"}) {
		t.Fatal(events)
	}
}
func TestNormalCleanupDoesNotDiscardUnexpectedApplicationData(t *testing.T) {
	events := []string{}
	if err := finishNormalTLS(cleanupPeer{events: &events, readErr: io.EOF, n: 1}, func() error { return nil }, func([]byte) (int, error) { return 0, io.EOF }); err == nil {
		t.Fatal("unexpected application data ignored")
	}
}
func TestNormalCleanupPreservesReadFailure(t *testing.T) {
	events := []string{}
	want := errors.New("synthetic read error")
	err := finishNormalTLS(cleanupPeer{events: &events, readErr: want}, func() error { return nil }, func([]byte) (int, error) { return 0, io.EOF })
	if !errors.Is(err, want) {
		t.Fatal(err)
	}
}
func TestNormalCleanupNoProgressIsNotEOF(t *testing.T) {
	events := []string{}
	if err := finishNormalTLS(cleanupPeer{events: &events}, func() error { return nil }, func([]byte) (int, error) { return 0, io.EOF }); !errors.Is(err, io.ErrNoProgress) {
		t.Fatal(err)
	}
}
func TestNormalCleanupClosesPhysicalSocketAfterCallbackError(t *testing.T) {
	var count atomic.Int32
	want := errors.New("synthetic finish error")
	wire := &normalShutdownConn{Conn: cleanupRaw{closes: &count}, beforeClose: func() error { return want }}
	if !errors.Is(wire.Close(), want) || !errors.Is(wire.Close(), want) || count.Load() != 1 {
		t.Fatal("close failure lost or socket released twice")
	}
}
func TestNormalCleanupConcurrentCloseWaitsForCompletion(t *testing.T) {
	var count atomic.Int32
	entered, release := make(chan struct{}), make(chan struct{})
	wire := &normalShutdownConn{Conn: cleanupRaw{closes: &count}, beforeClose: func() error { close(entered); <-release; return nil }}
	var wg sync.WaitGroup
	wg.Add(2)
	go func() {
		defer wg.Done()
		if err := wire.Close(); err != nil {
			t.Error(err)
		}
	}()
	<-entered
	go func() {
		defer wg.Done()
		if err := wire.Close(); err != nil {
			t.Error(err)
		}
	}()
	if count.Load() != 0 {
		t.Fatal("physical close preceded cleanup completion")
	}
	close(release)
	wg.Wait()
	if count.Load() != 1 {
		t.Fatal("physical close count", count.Load())
	}
}

func TestNormalCleanupDoesNotDiscardUnexpectedTCPData(t *testing.T) {
	events := []string{}
	err := finishNormalTLS(cleanupPeer{events: &events, readErr: io.EOF}, func() error { return nil }, func([]byte) (int, error) { return 1, nil })
	if err == nil {
		t.Fatal("unexpected TCP tail data ignored")
	}
}
func TestNormalCleanupPreservesTCPReadFailure(t *testing.T) {
	events := []string{}
	want := errors.New("synthetic TCP read error")
	err := finishNormalTLS(cleanupPeer{events: &events, readErr: io.EOF}, func() error { return nil }, func([]byte) (int, error) { return 0, want })
	if !errors.Is(err, want) {
		t.Fatal(err)
	}
}
