"""Real TLS controls for fixed-request framing and positive byte accounting."""

import hashlib
import json
import socket
import ssl
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from .demo import make_certificates
from .fixtures_v1 import OPENSSL
from .operation import Operation
from .tls_server import LocalTLSServer, RequestHandler


class LegacyFramingTests(unittest.TestCase):
    def test_eof_before_declared_length_cannot_accept_matching_payload(self):
        # Real handler and streams: the peer's write shutdown produces body EOF.
        # A payload equality check alone would accept the truncated declaration.
        for declared, expected_status in ((8, b"HTTP/1.1 200"), (9, b"HTTP/1.1 400")):
            with self.subTest(declared=declared):
                events, errors = [], []
                operation = Operation("1" * 32, b"abcdefgh")
                server = SimpleNamespace(
                    operation=operation,
                    # Callback completes within this iteration before captured variables change.
                    event=lambda kind, **fields: events.append({"event": kind, **fields}),  # noqa: B023
                )
                client, accepted = socket.socketpair()
                client.settimeout(3)
                accepted.settimeout(3)

                def handle():
                    try:
                        # Callback completes within this iteration before captured variables change.
                        RequestHandler(accepted, ("127.0.0.1", 12345), server)  # noqa: B023
                    except Exception as exc:
                        # Callback completes within this iteration before captured variables change.
                        errors.append(exc)  # noqa: B023
                    finally:
                        # Callback completes within this iteration before captured variables change.
                        accepted.close()  # noqa: B023

                worker = threading.Thread(target=handle, daemon=True)
                worker.start()
                try:
                    client.sendall(
                        (
                            f"POST /operations/{operation.operation_id} HTTP/1.1\r\n"
                            f"Host: localhost\r\nContent-Length: {declared}\r\n\r\n"
                        ).encode()
                        + operation.payload
                    )
                    client.shutdown(socket.SHUT_WR)
                    response = bytearray()
                    while chunk := client.recv(4096):
                        response.extend(chunk)
                finally:
                    client.close()
                    worker.join(4)
                self.assertFalse(worker.is_alive(), "handler did not stop on EOF")
                self.assertEqual(errors, [])
                self.assertTrue(response.startswith(expected_status), response)
                self.assertEqual(
                    any(e["event"] == "request_accepted" for e in events), declared == 8
                )
                self.assertEqual(
                    [e["byte_count"] for e in events if e["event"] == "body_received"], [8]
                )


@unittest.skipUnless(OPENSSL.is_file(), "recorded local OpenSSL unavailable")
class PlaintextFramingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="pqc-framing-")
        cls.ca, cls.cert, cls.key = make_certificates(OPENSSL, Path(cls.temporary.name))

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def send_request(self, declared_length):
        operation = Operation("1" * 32, b"abcdefgh")
        request = (
            f"POST /operations/{operation.operation_id} HTTP/1.1\r\n"
            f"Host: localhost\r\nContent-Length: {declared_length}\r\n\r\n"
        ).encode() + b"abcdefgh"
        server = LocalTLSServer(self.cert, self.key, operation, capture_plaintext=True).start()
        raw = client = None
        response = bytearray()
        try:
            raw = socket.create_connection(("127.0.0.1", server.server_port), timeout=3)
            context = ssl.create_default_context(cafile=str(self.ca))
            context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
            client = context.wrap_socket(raw, server_hostname="localhost")
            client.settimeout(3)
            # Keep the inconsistent declaration and complete body in one TLS write.
            client.sendall(request)
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response.extend(chunk)
            self.assertTrue(server.capture_finished.wait(3), "capture did not finish")
        finally:
            if client is not None:
                client.close()
            elif raw is not None:
                raw.close()
            self.assertTrue(server.close())
        return request, bytes(response), server.capture_snapshot()

    def test_shorter_declared_length_rejects_complete_payload_but_counts_receipt(self):
        request, response, snapshot = self.send_request(1)
        events = snapshot["events"]
        self.assertFalse(any(e["kind"] == "request_accepted" for e in events), snapshot)
        self.assertFalse(any(e["kind"] == "response_written" for e in events), snapshot)
        self.assertEqual(response, b"")
        self.assertTrue(snapshot["complete"], snapshot)
        reads = [e["details"] for e in events if e["kind"] == "plaintext_read"]
        self.assertEqual(sum(e["byte_count"] for e in reads), len(request))
        self.assertEqual(reads[-1]["plaintext_sha256"], hashlib.sha256(request).hexdigest())
        bodies = [e["details"] for e in events if e["kind"] == "body_received"]
        self.assertEqual(
            bodies, [{"byte_count": 8, "payload_sha256": hashlib.sha256(b"abcdefgh").hexdigest()}]
        )
        closes = [e["details"] for e in events if e["kind"] == "connection_closed"]
        self.assertEqual(len(closes), 1, snapshot)
        self.assertTrue(closes[0]["capture_complete"])
        self.assertEqual(closes[0]["plaintext_total"], len(request))
        self.assertEqual(closes[0]["terminal_reason"], "error")

    def test_matching_declared_length_accepts_complete_payload(self):
        _, response, snapshot = self.send_request(8)
        self.assertTrue(response.startswith(b"HTTP/1.1 200 OK\r\n"), response)
        self.assertEqual(
            json.loads(response.split(b"\r\n\r\n", 1)[1]),
            {"operation_id": "1" * 32, "payload_sha256": hashlib.sha256(b"abcdefgh").hexdigest()},
        )
        self.assertTrue(snapshot["complete"], snapshot)
        self.assertEqual(sum(e["kind"] == "request_accepted" for e in snapshot["events"]), 1)


if __name__ == "__main__":
    unittest.main()
