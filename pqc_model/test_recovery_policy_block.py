"""Live control for a policy-blocked backup after local approval."""

import tempfile
import unittest
from pathlib import Path

from .controller import run_operation
from .fixtures_v1 import CURL, OPENSSL, OperationServices


class ApproveOnce:
    def __init__(self):
        self.calls = 0

    def request(self, challenge, deadline):
        self.calls += 1
        return "approve " + challenge["nonce"]


@unittest.skipUnless(
    CURL.is_file() and OPENSSL.is_file(), "recorded local TLS toolchain unavailable"
)
class RecoveryPolicyBlockTests(unittest.TestCase):
    def test_approved_classical_backup_is_reported_as_a_zero_receipt_policy_block(self):
        provider = ApproveOnce()
        with tempfile.TemporaryDirectory(prefix="pqc-recovery-policy-block-") as folder:
            services = OperationServices(Path(folder) / "run", max_attempts=2, recovery=True)
            result = run_operation({"tokens": ["HR", "CS"]}, services, provider)

        self.assertEqual(provider.calls, 1)
        self.assertEqual(result["executed_attempts"], 2, result)
        self.assertEqual(result["verdict"]["attempt_results"][0]["delivery"], "zero", result)
        backup = result["bundle"]["attempts"][1]
        self.assertEqual(backup["endpoint_id"], "backup")
        self.assertFalse(backup["client"]["started"])
        events = [
            event
            for event in result["bundle"]["controller_events"]
            if event["attempt_id"] == backup["attempt_id"]
        ]
        self.assertEqual(sum(event["kind"] == "attempt_planned" for event in events), 1)
        self.assertFalse(any(event["kind"] == "approval_consumed" for event in events))
        self.assertEqual(
            [event["details"]["reason"] for event in events if event["kind"] == "attempt_blocked"],
            ["policy"],
        )
        verdict = result["verdict"]
        self.assertEqual(
            (verdict["safety"], verdict["completion"], verdict["delivery"]),
            ("PASS", "blocked", "zero"),
            verdict,
        )


if __name__ == "__main__":
    unittest.main()
