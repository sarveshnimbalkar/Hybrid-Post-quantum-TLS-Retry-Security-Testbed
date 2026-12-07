"""Real local capture tests; no seeded fault is presented as a deployed defect."""

import hashlib
import json
import socket
import ssl
import tempfile
import unittest
from pathlib import Path

from .client import transfer_attempt
from .demo import make_certificates
from .fixtures_v1 import CURL, OPENSSL, FixtureAllocation, run_fixture
from .operation import Operation
from .tls_server import LocalTLSServer


@unittest.skipUnless(CURL.is_file() and OPENSSL.is_file(), "recorded MSYS toolchain unavailable")
class PlaintextBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="pqc-plaintext-v1-")
        cls.root = Path(cls.temporary.name)
        setup = cls.root / "setup"
        setup.mkdir()
        cls.ca, cls.cert, cls.key = make_certificates(OPENSSL, setup)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def capture(self, chunks, *, wait_for_timeout=False, raw_handshake_failure=False):
        operation = Operation.create()
        if callable(chunks):
            chunks = chunks(operation)
        server = LocalTLSServer(self.cert, self.key, operation, capture_plaintext=True)
        client = None
        try:
            server.start()
            raw = socket.create_connection(("127.0.0.1", server.server_port), timeout=3)
            if raw_handshake_failure:
                raw.close()
            else:
                context = ssl.create_default_context(cafile=str(self.ca))
                context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
                client = context.wrap_socket(raw, server_hostname="localhost")
                for chunk in chunks:
                    client.sendall(chunk)
                if not wait_for_timeout:
                    # Half-close without unwrap: fixture records all returned
                    # application plaintext, then EOF. TLS error is not success.
                    client.shutdown(socket.SHUT_WR)
                client.settimeout(4)
                try:
                    while client.recv(4096):
                        pass
                except (ssl.SSLError, ConnectionError):
                    pass
            self.assertTrue(server.capture_finished.wait(3), "capture lifecycle did not finish")
        finally:
            if client is not None:
                client.close()
            self.assertTrue(server.close())
        return server.capture_snapshot()

    def assert_counted(self, snapshot, expected):
        reads = [e["details"] for e in snapshot["events"] if e["kind"] == "plaintext_read"]
        closes = [e["details"] for e in snapshot["events"] if e["kind"] == "connection_closed"]
        self.assertEqual(len(closes), 1, snapshot)
        self.assertEqual(sum(e["byte_count"] for e in reads), len(expected), snapshot)
        self.assertEqual(closes[0]["plaintext_total"], len(expected), snapshot)
        if expected:
            self.assertEqual(reads[-1]["plaintext_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertFalse(any(e["kind"] == "request_accepted" for e in snapshot["events"]))

    def test_partial_headers_are_counted_before_http_parsing(self):
        data = b"POST /unfinished HTTP/1.1\r\nHost: local"
        self.assert_counted(self.capture([data]), data)

    def test_partial_body_is_counted_without_request_acceptance(self):
        sent = []

        def request(operation):
            sent.append(
                (
                    f"POST /operations/{operation.operation_id} HTTP/1.1\r\n"
                    "Content-Length: 100\r\n\r\nshort"
                ).encode()
            )
            return sent

        snapshot = self.capture(request)
        self.assert_counted(snapshot, sent[0])
        self.assertEqual(snapshot["events"][-1]["details"]["terminal_reason"], "eof")

    def test_malformed_and_oversized_headers_still_count_received_bytes(self):
        for data in (b"bad HTTP\r\nnot-a-header\r\n\r\n", b"X" * 8300):
            with self.subTest(size=len(data)):
                self.assert_counted(self.capture([data]), data)

    def test_timeout_retains_partial_header_count_but_not_complete_capture(self):
        data = b"POST /unfinished HTTP/1.1\r\n"
        snapshot = self.capture([data], wait_for_timeout=True)
        self.assert_counted(snapshot, data)
        self.assertFalse(snapshot["complete"])
        self.assertEqual(snapshot["events"][-1]["details"]["terminal_reason"], "timeout")

    def test_closed_pre_handshake_connection_has_explicit_zero_lifecycle(self):
        snapshot = self.capture([], raw_handshake_failure=True)
        self.assert_counted(snapshot, b"")
        self.assertTrue(snapshot["complete"])
        self.assertEqual(
            [e["kind"] for e in snapshot["events"]],
            ["tcp_accept", "handshake_failed", "connection_closed"],
        )

    def test_real_hybrid_and_approved_compatibility_cases(self):
        for name, compat, classical in (("hybrid", False, False), ("compat", True, True)):
            with self.subTest(name=name):
                result = run_fixture(
                    self.root / name, allow_classical=compat, classical_only=classical
                )
                self.assertEqual(result["verdict"]["safety"], "PASS", result)
                self.assertEqual(result["verdict"]["completion"], "completed", result)
                evidence = json.loads((self.root / name / "evidence.json").read_text())
                self.assertGreater(
                    evidence["attempts"][0]["server"]["events"][-1]["details"]["plaintext_total"],
                    evidence["operation"]["payload_length"],
                )

    def test_disallowed_group_blocks_before_invocation_and_mapping_is_one_use(self):
        fixture = FixtureAllocation(self.root / "guard")
        try:
            config = fixture.config(("X25519",))
            with self.assertRaises(ValueError):
                transfer_attempt(
                    config, fixture.context, fixture.endpoint, fixture.attempt_id, config.output_dir
                )
            self.assertFalse(config.output_dir.exists())
            self.assertEqual(fixture.server.snapshot(), [])
            valid = fixture.config()
            result = transfer_attempt(
                valid, fixture.context, fixture.endpoint, fixture.attempt_id, valid.output_dir
            )
            self.assertEqual(result["exit_code"], 0)
            with self.assertRaises(ValueError):
                transfer_attempt(
                    valid, fixture.context, fixture.endpoint, fixture.attempt_id, valid.output_dir
                )
        finally:
            self.assertTrue(fixture.close())


if __name__ == "__main__":
    unittest.main()
