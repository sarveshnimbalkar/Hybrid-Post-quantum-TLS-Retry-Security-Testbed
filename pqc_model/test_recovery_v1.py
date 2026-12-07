"""Consent controls with real temporary trust-file hashes; no TLS execution claims."""

import copy
import hashlib
import tempfile
import threading
import time
import unittest
from pathlib import Path

from . import policy
from .operation import Operation
from .recovery import TTL_NS, CLIApprovalProvider, RecoveryManager


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ca = Path(self.tmp.name, "ca.pem").resolve()
        self.ca.write_bytes(b"local test bytes, not a TLS certificate")
        self.p = policy.make_policy(max_attempts=2, mode="recovery")
        endpoints = []
        for i, role in enumerate(("primary", "backup")):
            endpoints.append(
                dict(
                    endpoint_id=role,
                    priority=i,
                    role=role,
                    hostname=role + ".local",
                    address="127.0.0.1",
                    port=10000 + i,
                    ca_path=str(self.ca),
                    ca_sha256=hashlib.sha256(self.ca.read_bytes()).hexdigest(),
                    data_classes=["synthetic-v1"],
                    policy_ids=[self.p["policy_id"]],
                )
            )
        self.r = dict(schema="registry/v1", revision=1, endpoints=endpoints)
        self.o = policy.make_operation_record(
            Operation.create(), self.p, self.r, "primary", ["backup"]
        )
        self.now = 100
        self.m = RecoveryManager(self.p, self.r, self.o, clock=lambda: self.now)
        self.e = self.m.select_backup()

    def approve(self):
        c = self.m.challenge(self.e)
        return c, self.m.approve(c, "approve " + c["nonce"])

    def test_valid_once_and_nonce_shape(self):
        c, a = self.approve()
        self.assertRegex(c["nonce"], r"^[0-9a-f]{32}$")
        self.assertEqual(c["expires_monotonic_ns"] - c["issued_monotonic_ns"], TTL_NS)
        self.assertTrue(self.m.consume(a, self.e))
        with self.assertRaises(ValueError):
            self.m.consume(a, self.e)

    def test_exact_expiry_and_just_before(self):
        c, a = self.approve()
        self.now = c["expires_monotonic_ns"] - 1
        self.assertTrue(self.m.consume(a, self.e))
        m = RecoveryManager(self.p, self.r, self.o, clock=lambda: self.now)
        c = m.challenge(self.e)
        self.now = c["expires_monotonic_ns"]
        self.assertIsNone(m.approve(c, "approve " + c["nonce"]))
        self.assertEqual(m.last_decision, "expired")

    def test_approved_record_can_expire(self):
        c, a = self.approve()
        self.now = c["expires_monotonic_ns"]
        with self.assertRaises(ValueError):
            self.m.consume(a, self.e)

    def test_reject_eof_invalid_are_terminal(self):
        for response, decision in [
            ("reject", "rejected"),
            (None, "rejected"),
            ("", "rejected"),
            ("approve wrong", "invalid"),
        ]:
            m = RecoveryManager(self.p, self.r, self.o, clock=lambda: self.now)
            c = m.challenge(self.e)
            self.assertIsNone(m.approve(c, response))
            self.assertEqual(m.last_decision, decision)
            self.assertIsNone(m.approve(c, "approve " + c["nonce"]))

    def test_binding_mutation_rejected_for_each_field(self):
        for field in (
            "operation_id",
            "payload_sha256",
            "endpoint_id",
            "policy_id",
            "registry_sha256",
            "nonce",
            "decision",
            "issued_monotonic_ns",
            "expires_monotonic_ns",
        ):
            m = RecoveryManager(self.p, self.r, self.o, clock=lambda: self.now)
            c = m.challenge(self.e)
            a = m.approve(c, "approve " + c["nonce"])
            a[field] = "tampered"
            with self.assertRaises(ValueError):
                m.consume(a, self.e)

    def test_foreign_manager_and_clock_rollback(self):
        c, a = self.approve()
        other = RecoveryManager(self.p, self.r, self.o, clock=lambda: self.now)
        with self.assertRaises(ValueError):
            other.consume(a, self.e)
        self.now -= 1
        with self.assertRaises(ValueError):
            self.m.consume(a, self.e)

    def test_input_snapshots_and_endpoint_mutation(self):
        self.r["revision"] = 4
        self.o["payload_sha256"] = "0" * 64
        c, a = self.approve()
        bad = copy.deepcopy(self.e)
        bad["hostname"] = "other.local"
        with self.assertRaises(ValueError):
            self.m.consume(a, bad)

    def test_changed_ca_cancels_consumption(self):
        c, a = self.approve()
        self.ca.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.m.consume(a, self.e)

    def test_atomic_racing_consumers(self):
        c, a = self.approve()
        results = []

        def run():
            try:
                results.append(self.m.consume(a, self.e))
            except ValueError:
                results.append(False)

        threads = [threading.Thread(target=run) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count(True), 1)

    def test_unauthorized_registry_rejected(self):
        self.r["endpoints"][1]["policy_ids"] = ["0" * 64]
        self.o["registry_sha256"] = policy.canonical_hash(self.r)
        with self.assertRaises(ValueError):
            RecoveryManager(self.p, self.r, self.o)

    def test_cli_eof_and_stalled_input_bounded(self):
        c = self.m.challenge(self.e)

        def eof():
            raise EOFError

        provider = CLIApprovalProvider(input_fn=eof, output_fn=lambda _: None)
        self.assertIsNone(provider.request(c, time.monotonic_ns() + 10_000_000))
        gate = threading.Event()
        provider = CLIApprovalProvider(input_fn=lambda: gate.wait(), output_fn=lambda _: None)
        started = time.monotonic()
        try:
            self.assertIsNone(provider.request(c, time.monotonic_ns() + 20_000_000))
            self.assertLess(time.monotonic() - started, 0.5)
        finally:
            gate.set()


if __name__ == "__main__":
    unittest.main()
