"""Raw relay diagnostics survive normalization and remain hash-verifiable."""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from .fixtures_v1 import collect_bundle
from .test_contract_v1 import golden_case


class RawCaptureTests(unittest.TestCase):
    def sources(self, output, *, reset_diagnostics=True):
        bundle = golden_case()["bundle"]
        attempt = bundle["attempts"][0]
        raw_observation = {
            **attempt["wire"]["observations"][0],
            "closed_without_serverhello": False,
            "producer_extra": "retain me",
        }
        relay = SimpleNamespace(observations=[raw_observation])
        if reset_diagnostics:
            relay.reset_outcomes = [{"side": "client", "setsockopt_ok": True, "close_ok": True}]
        allocation = SimpleNamespace(
            output=output,
            attempt_id=attempt["attempt_id"],
            run_id=bundle["run_id"],
            server=SimpleNamespace(capture_snapshot=lambda: copy.deepcopy(attempt["server"])),
            relay=relay,
            cleanup_ok=True,
            context=SimpleNamespace(record=bundle["operation"]),
            policy=bundle["policy"],
            registry=bundle["registry"],
            environment=bundle["environment"],
            endpoint=bundle["registry"]["endpoints"][0],
        )
        client = dict(
            metadata={"http_code": 200, "num_connects": 1, "ssl_verify_result": 0},
            groups=["X25519MLKEM768"],
            exit_code=0,
            response=attempt["client"]["ack"],
            effective_config_sha256="e" * 64,
            started_monotonic_ns=1001,
            finished_monotonic_ns=1002,
        )
        return allocation, client

    def test_raw_observer_fields_and_reset_outcomes_are_saved_and_manifested(self):
        # Deleting persistence or normalizing away producer fields breaks this.
        with tempfile.TemporaryDirectory() as folder:
            allocation, client = self.sources(Path(folder))
            bundle = collect_bundle(allocation, client, ("X25519MLKEM768",), 1000)
            path = Path(folder) / "relay-1.raw.json"
            self.assertTrue(path.is_file(), "raw relay evidence was not retained")
            saved = json.loads(path.read_text())
            self.assertEqual(saved["observations"], allocation.relay.observations)
            self.assertEqual(saved["reset_outcomes"], allocation.relay.reset_outcomes)
            self.assertEqual(saved["attempt_id"], allocation.attempt_id)
            self.assertEqual(saved["run_id"], allocation.run_id)
            entry = next(row for row in bundle["artifact_manifest"] if row["path"] == path.name)
            self.assertEqual(entry["state"], "present")
            self.assertEqual(entry["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertNotIn("producer_extra", bundle["attempts"][0]["wire"]["observations"][0])

    def test_later_attempt_retains_prior_capture_and_legacy_relay_needs_no_reset_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            allocation, client = self.sources(Path(folder), reset_diagnostics=False)
            collect_bundle(allocation, client, ("X25519MLKEM768",), 1000)
            first = Path(folder) / "relay-1.raw.json"
            self.assertTrue(first.is_file(), "legacy relay raw capture missing")
            original = first.read_bytes()
            self.assertEqual(json.loads(original)["reset_outcomes"], [])
            allocation.attempt_id = allocation.attempt_id.rsplit(":", 1)[0] + ":2"
            allocation.relay.observations[0]["producer_extra"] = "second capture"
            bundle = collect_bundle(allocation, client, ("X25519MLKEM768",), 2000)
            self.assertEqual(first.read_bytes(), original)
            second = Path(folder) / "relay-2.raw.json"
            self.assertTrue(second.is_file())
            self.assertEqual(
                json.loads(second.read_bytes())["observations"][0]["producer_extra"],
                "second capture",
            )
            manifested = {row["path"]: row["sha256"] for row in bundle["artifact_manifest"]}
            self.assertEqual(manifested[first.name], hashlib.sha256(original).hexdigest())
            self.assertEqual(
                manifested[second.name], hashlib.sha256(second.read_bytes()).hexdigest()
            )


if __name__ == "__main__":
    unittest.main()
