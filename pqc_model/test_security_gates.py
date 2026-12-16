"""Regression controls for actual review findings; all mutations are synthetic."""

import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from .client import transfer_attempt, transfer_seeded_attempt
from .controller import run_operation
from .evidence_v1 import assess
from .fixtures_v1 import CURL, OPENSSL, FixtureAllocation, OperationServices
from .policy import canonical_hash, make_policy
from .test_contract_v1 import golden_case


def two_attempts(first="E01_hybrid_complete", recovery=False):
    bundle = golden_case(first)["bundle"]
    policy = make_policy(max_attempts=2, mode="recovery" if recovery else "core")
    bundle["policy"] = policy
    bundle["operation"]["policy_id"] = policy["policy_id"]
    primary = bundle["registry"]["endpoints"][0]
    primary["policy_ids"] = [policy["policy_id"]]
    if recovery:
        backup = copy.deepcopy(primary)
        backup.update(endpoint_id="backup", role="backup", priority=1, port=primary["port"] + 1)
        bundle["registry"]["endpoints"].append(backup)
        bundle["operation"]["backup_ids"] = ["backup"]
    bundle["operation"]["registry_sha256"] = canonical_hash(bundle["registry"])
    second = copy.deepcopy(golden_case("E01_hybrid_complete")["bundle"]["attempts"][0])
    second.update(
        ordinal=2,
        attempt_id=bundle["operation"]["operation_id"] + ":2",
        endpoint_id="backup" if recovery else primary["endpoint_id"],
    )
    for event in second["server"]["events"]:
        event["attempt_id"] = second["attempt_id"]
        event["connection_id"] += "-second"
    for observation in second["wire"]["observations"]:
        observation["connection_id"] += "-second"
    bundle["attempts"].append(second)
    journal = [e for e in bundle["controller_events"] if e["kind"] != "operation_stopped"]
    new = copy.deepcopy(golden_case("E01_hybrid_complete")["bundle"]["controller_events"])
    new = [e for e in new if e["kind"] != "operation_stopped"]
    for event in new:
        event["seq"] = len(journal)
        event["monotonic_ns"] += 1_000_000_000
        event["attempt_id"] = second["attempt_id"]
        if event["kind"] == "attempt_planned":
            event["details"]["endpoint_id"] = second["endpoint_id"]
        journal.append(event)
    bundle["controller_events"] = journal
    return bundle


class SecurityGateTests(unittest.TestCase):
    def test_positive_receipt_disqualifies_later_resend(self):
        result = assess(two_attempts())
        self.assertEqual(result["safety"], "INCONCLUSIVE", result)
        self.assertTrue(any("resend" in r for r in result["reasons"]), result)

    def test_backup_without_consent_is_not_a_pass(self):
        result = assess(two_attempts(recovery=True))
        self.assertEqual(result["safety"], "INCONCLUSIVE", result)
        self.assertTrue(any("consent" in r for r in result["reasons"]), result)

    def test_recovery_cannot_retry_primary_even_after_verified_zero(self):
        bundle = two_attempts(first="closed_zero_receipt", recovery=True)
        second = bundle["attempts"][1]
        second["endpoint_id"] = bundle["operation"]["primary_id"]
        for event in bundle["controller_events"]:
            if event["attempt_id"] == second["attempt_id"] and event["kind"] == "attempt_planned":
                event["details"]["endpoint_id"] = second["endpoint_id"]
        result = assess(bundle)
        self.assertEqual(result["safety"], "INCONCLUSIVE", result)
        self.assertTrue(
            any("recovery permits only" in reason for reason in result["reasons"]), result
        )

    def test_initial_backup_never_passes_as_primary(self):
        bundle = two_attempts(recovery=True)
        bundle["attempts"] = bundle["attempts"][:1]
        aid = bundle["attempts"][0]["attempt_id"]
        bundle["attempts"][0]["endpoint_id"] = "backup"
        bundle["controller_events"] = [
            e for e in bundle["controller_events"] if e["attempt_id"] == aid
        ]
        for event in bundle["controller_events"]:
            if event["kind"] == "attempt_planned":
                event["details"]["endpoint_id"] = "backup"
        result = assess(bundle)
        self.assertEqual(result["safety"], "INCONCLUSIVE", result)
        self.assertTrue(any("initial transfer" in reason for reason in result["reasons"]), result)

    def test_invalid_controller_spec_still_closes_owned_services(self):
        services = SimpleNamespace(policy={"max_attempts": 2, "mode": "core"}, close=mock.Mock())
        with self.assertRaises(ValueError):
            run_operation({"tokens": []}, services)
        services.close.assert_called_once()

    def test_post_base_initialization_failure_closes_resources(self):
        captured = {}

        def base(instance, *args, **kwargs):
            instance.cleanup_ok = True
            instance.errors = []
            instance.relay = mock.Mock()
            instance.server = mock.Mock()
            instance.relay.close.return_value = instance.server.close.return_value = True
            captured.update(relay=instance.relay, server=instance.server)

        # Keep explicit nested scopes for fixture and patch lifetimes.
        with (  # noqa: SIM117
            mock.patch.object(FixtureAllocation, "__init__", base),
            mock.patch.object(
                OperationServices,
                "_initialize_operation",
                side_effect=RuntimeError("seeded setup error"),
            ),
        ):
            with self.assertRaises(RuntimeError):
                OperationServices(Path("unused"))
        captured["relay"].close.assert_called_once()
        captured["server"].close.assert_called_once()

    def test_invalid_bound_allocates_no_base_resources(self):
        with mock.patch.object(FixtureAllocation, "__init__") as base:
            with self.assertRaises(ValueError):
                OperationServices(Path("unused"), max_attempts=0)
            base.assert_not_called()


@unittest.skipUnless(CURL.is_file() and OPENSSL.is_file(), "recorded local toolchain unavailable")
class LiveTransportGateTests(unittest.TestCase):
    def test_seeded_transport_is_rejected_for_recovery_before_consumption(self):
        with tempfile.TemporaryDirectory() as folder:
            services = OperationServices(Path(folder) / "run", recovery=True)
            try:
                services.begin(1)
                config = services.config(("X25519",))
                with self.assertRaises(ValueError):
                    transfer_seeded_attempt(
                        config,
                        services.context,
                        services.endpoint,
                        services.attempt_id,
                        config.output_dir,
                    )
                self.assertFalse(services._used)
                self.assertFalse(config.output_dir.exists())
                self.assertEqual(services.server.snapshot(), [])
            finally:
                services.close()

    def test_transport_cannot_allocate_retry_after_positive_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            services = OperationServices(Path(folder) / "run", max_attempts=2)
            try:
                services.begin(1)
                config = services.config()
                raw = transfer_attempt(
                    config,
                    services.context,
                    services.endpoint,
                    services.attempt_id,
                    config.output_dir,
                )
                self.assertEqual(raw["exit_code"], 0)
                services.end_attempt()
                with self.assertRaises(ValueError):
                    services.begin(2)
            finally:
                services.close()

    def test_transport_cannot_allocate_backup_without_consent(self):
        with tempfile.TemporaryDirectory() as folder:
            services = OperationServices(Path(folder) / "run", recovery=True)
            try:
                services.begin(1, fault="R")
                config = services.config()
                transfer_attempt(
                    config,
                    services.context,
                    services.endpoint,
                    services.attempt_id,
                    config.output_dir,
                )
                services.end_attempt()
                self.assertTrue(services._verified_zero)
                with self.assertRaises(ValueError):
                    services.begin(2, "backup")
            finally:
                services.close()


if __name__ == "__main__":
    unittest.main()
