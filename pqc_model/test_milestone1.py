"""Independent Milestone 1 evidence and real localhost negative controls."""

import contextlib
import copy
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from .client import transfer
from .demo import assess, load_relay, make_certificates, run
from .operation import Operation
from .tls_server import LocalTLSServer
from .toolchain import CURL, OPENSSL


def evidence(operation):
    client = {
        "exit_code": 0,
        "metadata": {"http_code": 200, "ssl_verify_result": 0, "num_connects": 1},
        "groups": ["X25519MLKEM768"],
        "response": operation.acknowledgement,
    }
    events = [
        {"event": "tcp_accept", "connection_id": 1, "peer_port": 12345},
        {"event": "handshake_complete", "tls_version": "TLSv1.3", "session_reused": False},
        {
            "event": "body_received",
            "byte_count": len(operation.payload),
            "payload_sha256": operation.payload_sha256,
        },
        {"event": "request_accepted", **operation.acknowledgement},
        {"event": "response_written"},
    ]
    wire = [
        {
            "serverhello_seen": True,
            "group": "X25519MLKEM768",
            "relay_closed": True,
            "errors": [],
            "upstream_local_port": 12345,
        }
    ]
    return client, events, wire


class EvidenceTests(unittest.TestCase):
    def test_complete_evidence_passes(self):
        op = Operation.create()
        self.assertTrue(all(assess(op, *evidence(op), True).values()))

    def test_false_pass_mutations(self):
        op = Operation.create()
        mutations = {
            "wrong_ack_operation": lambda c, e, w: c["response"].update(operation_id="other"),
            "wrong_ack_digest": lambda c, e, w: c["response"].update(payload_sha256="0" * 64),
            "wrong_receipt_digest": lambda c, e, w: e[2].update(payload_sha256="0" * 64),
            "short_body": lambda c, e, w: e[2].update(byte_count=1),
            "wrong_acceptance": lambda c, e, w: e[3].update(operation_id="other"),
            "resumption": lambda c, e, w: e[1].update(session_reused=True),
            "old_tls": lambda c, e, w: e[1].update(tls_version="TLSv1.2"),
            "wrong_wire_group": lambda c, e, w: w[0].update(group="X25519"),
            "wrong_client_group": lambda c, e, w: c.update(groups=["X25519"]),
            "wire_errors": lambda c, e, w: w[0].update(errors=["truncated"]),
            "wire_not_closed": lambda c, e, w: w[0].update(relay_closed=False),
            "wire_mapping": lambda c, e, w: w[0].update(upstream_local_port=999),
            "missing_wire_errors": lambda c, e, w: w[0].pop("errors"),
            "missing_both_ports": lambda c, e, w: (
                w[0].update(upstream_local_port=None),
                e[0].update(peer_port=None),
            ),
            "response_before_handshake": lambda c, e, w: e.reverse(),
            "duplicate_body": lambda c, e, w: e.append(copy.deepcopy(e[2])),
            "duplicate_handshake": lambda c, e, w: e.append(copy.deepcopy(e[1])),
            "extra_connection": lambda c, e, w: c["metadata"].update(num_connects=2),
            "certificate_failed": lambda c, e, w: c["metadata"].update(ssl_verify_result=20),
            "client_failed": lambda c, e, w: c.update(exit_code=60),
            "bad_status": lambda c, e, w: c["metadata"].update(http_code=503),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label):
                client, events, wire = copy.deepcopy(evidence(op))
                mutate(client, events, wire)
                self.assertFalse(all(assess(op, client, events, wire, True).values()))
        self.assertFalse(all(assess(op, *evidence(op), False).values()))

    def test_missing_fields_are_inconclusive(self):
        op = Operation.create()
        for bundle in ((None, [], []), ({}, [None], []), ({}, [], None)):
            with self.subTest(bundle=bundle):
                self.assertFalse(all(assess(op, *bundle, True).values()))

    def test_relay_failed_thread_start_cleans_up(self):
        relay = load_relay()(1)
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with mock.patch(  # noqa: SIM117
            "threading.Thread.start", side_effect=RuntimeError("seeded startup failure")
        ):
            with self.assertRaisesRegex(RuntimeError, "seeded"):
                relay.start()
        self.assertTrue(relay.close())
        self.assertEqual(relay.listener.fileno(), -1)

    def test_missing_tool_persists_inconclusive_result(self):
        with tempfile.TemporaryDirectory(prefix="pqc-missing-tool-") as temporary:
            root = pathlib.Path(temporary)
            with contextlib.redirect_stdout(io.StringIO()):
                code = run(root / "missing-curl.exe", OPENSSL, root)
            self.assertEqual(code, 1)
            reports = list(root.glob("*/result.json"))
            self.assertEqual(len(reports), 1)
            report = json.loads(reports[0].read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "inconclusive")
            self.assertIn("error", report)
            self.assertTrue(report["cleanup_ok"])


@unittest.skipUnless(CURL.is_file() and OPENSSL.is_file(), "MSYS curl/OpenSSL unavailable")
class LiveTLSControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="pqc-validation-")
        cls.root = pathlib.Path(cls.temporary.name)
        for folder in ("trusted", "untrusted"):
            (cls.root / folder).mkdir()
        cls.ca, cls.cert, cls.key = make_certificates(OPENSSL, cls.root / "trusted")
        cls.other_ca, _, _ = make_certificates(OPENSSL, cls.root / "untrusted")

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def run_transfer(self, name, hostname="localhost", untrusted=False, classical=False):
        output = self.root / ("transfer-" + name)
        output.mkdir()
        op = Operation.create()
        server = LocalTLSServer(self.cert, self.key, op, classical_only=classical).start()
        relay = None
        try:
            relay = load_relay()(server.server_port).start()
            client = transfer(
                CURL,
                relay.port,
                self.other_ca if untrusted else self.ca,
                op,
                output,
                hostname=hostname,
            )
            client["test_stderr"] = (output / "client.stderr.log").read_text(encoding="utf-8")
        finally:
            relay_closed = relay.close() if relay else True
            server_closed = server.close()
        self.assertTrue(relay_closed and server_closed)
        return op, client, server.snapshot(), relay.observations

    def test_positive_hybrid_receipt(self):
        op, client, events, wire = self.run_transfer("positive")
        checks = assess(op, client, events, wire, True)
        self.assertTrue(all(checks.values()), (checks, client))

    def assert_refused_without_body(self, evidence_bundle, expected_code):
        op, client, events, wire = evidence_bundle
        self.assertEqual(client["exit_code"], expected_code, client)
        self.assertEqual(len([e for e in events if e["event"] == "tcp_accept"]), 1)
        self.assertFalse(
            any(
                e["event"] in ("body_received", "request_accepted", "response_written")
                for e in events
            )
        )
        self.assertFalse(all(assess(op, client, events, wire, True).values()))

    def test_wrong_hostname_rejected(self):
        self.assert_refused_without_body(self.run_transfer("hostname", hostname="wrong.local"), 60)

    def test_untrusted_ca_rejected(self):
        self.assert_refused_without_body(self.run_transfer("untrusted", untrusted=True), 60)

    def test_classical_only_rejected(self):
        self.assert_refused_without_body(self.run_transfer("classical", classical=True), 35)


if __name__ == "__main__":
    unittest.main()
