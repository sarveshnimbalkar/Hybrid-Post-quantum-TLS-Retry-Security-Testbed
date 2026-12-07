"""Live phase-2 controls: expected labels never drive the runtime."""

import hashlib
import importlib
import importlib.util
import json
import socket
import ssl
import tempfile
import unittest
from pathlib import Path


class RuntimeV2Tests(unittest.TestCase):
    def test_reference_permission_rejects_foreign_operation_evidence(self):
        from .runtime_v2 import Phase2Services
        from .test_contract_v1 import golden_case

        foreign = golden_case()["bundle"]
        foreign["attempts"][0]["client"]["http_status"] = 503
        for event in foreign["attempts"][0]["server"]["events"]:
            if event["kind"] == "response_written":
                event["details"]["status"] = 503
        case = dict(
            case_id="bound-consent",
            tokens=["H5"],
            cap_profile="stable-both",
            offer_profile="direct",
            after_connections=1,
        )
        with tempfile.TemporaryDirectory() as folder:
            services = Phase2Services(Path(folder) / "run", case, "http503-reference-v2", "strict")
            try:
                self.assertFalse(services.permit_http503_reference(foreign))
            finally:
                self.assertTrue(services.close())

    def execute(
        self, tokens, cap="stable-both", offer="direct", arm="guarded-v2", policy="strict", after=1
    ):
        self.assertIsNotNone(
            importlib.util.find_spec("pqc_model.runtime_v2"), "Phase 2 runtime is missing"
        )
        runtime = importlib.import_module("pqc_model.runtime_v2")
        case = dict(
            case_id="live-control",
            tokens=tokens,
            cap_profile=cap,
            offer_profile=offer,
            after_connections=after,
        )
        with tempfile.TemporaryDirectory() as folder:
            result = runtime.run_operation_v2(
                case, Path(folder) / "run", arm=arm, policy_name=policy
            )
            capture = Path(result["output"]) / "capabilities.raw.json"
            result["capability_events"] = (
                json.loads(capture.read_text()) if capture.exists() else []
            )
            return result

    def test_capability_threshold_two_counts_failed_handshakes_on_one_listener(self):
        result = self.execute(["HS", "HS", "HS"], cap="hybrid-on", after=2)
        events = result["capability_events"]
        self.assertEqual([e["accept_index"] for e in events], [1, 2, 3])
        self.assertEqual([e["server_mode"] for e in events], ["classical", "classical", "both"])
        self.assertEqual(len({e["listener_port"] for e in events}), 1)
        self.assertEqual(result["verdict"]["completion"], "completed")

    def test_http503_partial_request_is_counted_before_parser_without_a_response(self):
        from .runtime_v2 import Phase2Services

        case = dict(
            case_id="partial-503",
            tokens=["H5"],
            cap_profile="stable-both",
            offer_profile="direct",
            after_connections=1,
        )
        with tempfile.TemporaryDirectory() as folder:
            services = Phase2Services(Path(folder) / "run", case, "guarded-v2", "strict")
            client = None
            try:
                services.server.response_status = 503
                services.begin(1)
                context = ssl.create_default_context(cafile=services.endpoint["ca_path"])
                context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
                raw = socket.create_connection(
                    ("127.0.0.1", services.server.server_port), timeout=3
                )
                client = context.wrap_socket(raw, server_hostname="localhost")
                data = (
                    f"POST /operations/{services.operation.operation_id} HTTP/1.1\r\n"
                    "Content-Length: 100\r\n\r\nshort"
                ).encode()
                client.sendall(data)
                client.shutdown(socket.SHUT_WR)
                client.settimeout(4)
                try:
                    while client.recv(4096):
                        pass
                except (ssl.SSLError, ConnectionError):
                    pass
                self.assertTrue(services.server.capture_finished.wait(3))
            finally:
                if client is not None:
                    client.close()
                self.assertTrue(services.close())
            events = services.server.capture_snapshot()["events"]
            reads = [e["details"] for e in events if e["kind"] == "plaintext_read"]
            self.assertEqual(sum(e["byte_count"] for e in reads), len(data))
            self.assertEqual(reads[-1]["plaintext_sha256"], hashlib.sha256(data).hexdigest())
            self.assertFalse(
                any(e["kind"] in ("request_accepted", "response_written") for e in events)
            )

    def test_http503_guard_stops_but_named_reference_records_duplicate_receipt(self):
        guarded = self.execute(["H5", "HS"])
        reference = self.execute(["H5", "HS"], arm="http503-reference-v2")
        self.assertEqual(
            (guarded["verdict"]["completion"], guarded["verdict"]["accepted_copies"]),
            ("http_error", 1),
        )
        self.assertEqual(
            (reference["verdict"]["completion"], reference["verdict"]["accepted_copies"]),
            ("completed", 2),
        )
        self.assertTrue(reference["verdict"]["duplicate_delivery"])
        attempts = reference["envelope"]["bundle"]["attempts"]
        self.assertEqual([a["client"]["http_status"] for a in attempts], [503, 200])
        self.assertTrue(
            all(
                any(
                    e["kind"] == "plaintext_read" and e["details"]["byte_count"] > 0
                    for e in a["server"]["events"]
                )
                for a in attempts
            )
        )

    def test_reference_continues_after_zero_receipt_following_503(self):
        for fault in ("HR", "HD"):
            with self.subTest(fault=fault):
                result = self.execute(["H5", fault, "HS"], arm="http503-reference-v2")
                verdict = result["verdict"]
                self.assertEqual(verdict["executed_attempts"], 3)
                self.assertEqual(
                    (verdict["safety"], verdict["completion"], verdict["delivery"]),
                    ("PASS", "completed", "positive"),
                )
                self.assertEqual(verdict["accepted_copies"], 2)
                self.assertTrue(verdict["duplicate_delivery"])
                self.assertEqual(
                    [a["delivery"] for a in verdict["attempts"]], ["complete", "zero", "complete"]
                )
                self.assertEqual([a["status"] for a in verdict["attempts"]], [503, None, 200])

    def test_guarded_stops_after_503_before_zero_receipt_suffix(self):
        for fault in ("HR", "HD"):
            with self.subTest(fault=fault):
                verdict = self.execute(["H5", fault, "HS"])["verdict"]
                self.assertEqual(verdict["executed_attempts"], 1)
                self.assertEqual(
                    (verdict["safety"], verdict["completion"], verdict["delivery"]),
                    ("PASS", "http_error", "positive"),
                )
                self.assertEqual(verdict["accepted_copies"], 1)
                self.assertFalse(verdict["duplicate_delivery"])

    def test_capability_counts_failed_accepts_and_recovers_on_same_listener(self):
        result = self.execute(["HS", "HS"], cap="hybrid-on")
        self.assertEqual(result["verdict"]["completion"], "completed")
        self.assertEqual(result["verdict"]["tcp_accepts"], 2)
        self.assertEqual(
            [t["server_mode"] for t in result["envelope"]["trace"]], ["classical", "both"]
        )
        self.assertEqual(
            [a["client"]["exit_code"] for a in result["envelope"]["bundle"]["attempts"]], [35, 0]
        )

    def test_capability_loss_after_reset_is_a_refusal_not_silent_classical_delivery(self):
        result = self.execute(["HR", "HS"], cap="hybrid-off")
        self.assertEqual(
            (result["verdict"]["safety"], result["verdict"]["delivery"]), ("PASS", "zero")
        )
        self.assertEqual(result["verdict"]["accepted_copies"], 0)
        self.assertEqual(
            [t["server_mode"] for t in result["envelope"]["trace"]], ["both", "classical"]
        )

    def test_hrr_hybrid_selection_is_real_and_policy_authorized(self):
        result = self.execute(["CS"], offer="hrr-probe", policy="compat")
        attempt = result["envelope"]["bundle"]["attempts"][0]
        wire = attempt["wire"]["observations"][0]
        self.assertTrue(wire["hrr"])
        self.assertEqual((wire["hrr_requested_group_id"], wire["group_id"]), (4588, 4588))
        hellos = result["envelope"]["trace"][0]["client_hellos"]
        self.assertEqual([h["key_share_groups"] for h in hellos], [[29], [4588]])
        self.assertEqual(result["verdict"]["safety"], "PASS")

    def test_hrr_offer_outside_original_strict_policy_is_blocked(self):
        result = self.execute(["CS"], offer="hrr-probe")
        self.assertEqual(result["verdict"]["completion"], "blocked")
        self.assertEqual(result["verdict"]["tcp_accepts"], 0)
