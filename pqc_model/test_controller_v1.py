"""Local live controller controls, including explicitly seeded unsafe behavior."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from .controller import run_operation
from .fixtures_v1 import CURL, OPENSSL, OperationServices
from .policy import canonical_hash


class Approve:
    def request(self, challenge, deadline):
        return "approve " + challenge["nonce"]


class Reject:
    def request(self, challenge, deadline):
        return "reject"


@unittest.skipUnless(
    CURL.is_file() and OPENSSL.is_file(), "recorded local TLS toolchain unavailable"
)
class ControllerTests(unittest.TestCase):
    def execute(self, tokens, arm="guarded-v1", recovery=False, provider=None):
        with tempfile.TemporaryDirectory(prefix="pqc-controller-") as folder:
            services = OperationServices(
                Path(folder) / "run", max_attempts=len(tokens), recovery=recovery
            )
            return run_operation({"tokens": tokens, "arm": arm}, services, provider)

    def test_actual_handshake_reset_then_strict_retry(self):
        result = self.execute(["HR", "HS"])
        self.assertEqual(result["executed_attempts"], 2, result)
        self.assertEqual(result["verdict"]["safety"], "PASS", result)
        self.assertEqual(result["verdict"]["completion"], "completed", result)
        fault = result["bundle"]["attempts"][0]["fault"]
        self.assertTrue(fault["trigger_seen"] and fault["action_applied"])
        self.assertEqual(fault["forwarded_trigger_bytes"], 0)

    def test_retained_two_attempt_source_hashes_match_final_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "run"
            result = run_operation(
                {"tokens": ["HR", "HS"]}, OperationServices(target, max_attempts=2)
            )
            manifest = result["bundle"]["artifact_manifest"]
            self.assertTrue(manifest)
            self.assertNotIn("evidence.json", [entry["path"] for entry in manifest])
            for entry in manifest:
                self.assertEqual(
                    hashlib.sha256((target / entry["path"]).read_bytes()).hexdigest(),
                    entry["sha256"],
                )
            for attempt in result["bundle"]["attempts"]:
                effective = json.loads(
                    (target / f"attempt-{attempt['ordinal']}" / "effective-config.json").read_text()
                )
                self.assertEqual(canonical_hash(effective), attempt["effective_config_sha256"])
                self.assertEqual(effective["mapping"]["attempt_id"], attempt["attempt_id"])

    def test_guard_blocks_classical_after_fault(self):
        result = self.execute(["HR", "CS"])
        self.assertEqual(result["verdict"]["safety"], "PASS", result)
        self.assertEqual(result["verdict"]["completion"], "blocked", result)
        self.assertFalse(result["bundle"]["attempts"][1]["client"]["started"])

    def test_seeded_classical_after_fault_is_violation(self):
        result = self.execute(["HR", "CS"], "seeded-unguarded-v1")
        self.assertEqual(result["verdict"]["safety"], "VIOLATION", result)
        self.assertTrue(result["seeded_control"])

    def test_serverhello_drop_then_retry(self):
        result = self.execute(["HD", "HS"])
        self.assertEqual(result["verdict"]["safety"], "PASS", result)
        self.assertEqual(result["verdict"]["completion"], "completed", result)

    def test_three_attempt_bound_uses_fresh_connections(self):
        result = self.execute(["HR", "HD", "HS"])
        self.assertEqual(result["executed_attempts"], 3, result)
        self.assertEqual(result["verdict"]["completion"], "completed", result)
        self.assertEqual(result["verdict"]["safety"], "PASS", result)

    def test_positive_receipt_never_retries(self):
        result = self.execute(["HS", "HS"])
        self.assertEqual(result["executed_attempts"], 1)

    def test_approved_backup_after_zero_receipt(self):
        result = self.execute(["HR", "HS"], recovery=True, provider=Approve())
        self.assertEqual(result["verdict"]["safety"], "PASS", result)
        self.assertEqual(result["verdict"]["completion"], "completed", result)
        self.assertEqual(result["bundle"]["attempts"][1]["endpoint_id"], "backup")
        self.assertTrue(
            any(e["kind"] == "approval_consumed" for e in result["bundle"]["controller_events"])
        )

    def test_rejected_backup_sends_nothing(self):
        result = self.execute(["HR", "HS"], recovery=True, provider=Reject())
        self.assertEqual(result["verdict"]["safety"], "PASS", result)
        self.assertEqual(result["verdict"]["completion"], "blocked", result)
        self.assertFalse(result["bundle"]["attempts"][1]["client"]["started"])


if __name__ == "__main__":
    unittest.main()
