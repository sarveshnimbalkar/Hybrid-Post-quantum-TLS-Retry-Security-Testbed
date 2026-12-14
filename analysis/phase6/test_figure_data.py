import json
import tempfile
import unittest
from pathlib import Path

import figure_data
from figure_data import aggregate_cells, canonical_hash, confusion, timeline_events, verify_hash


class FigureDataTests(unittest.TestCase):
    def row(self, verdict="PASS", valid=True):
        return {
            "case_id": "case",
            "configuration": "config",
            "repeat": 0,
            "observed": {"safety": verdict},
            "scenario_validation": {"valid": valid},
            "ablations": {"full_linkage": {"safety": verdict}},
        }

    def test_actual_denominators_and_invalid(self):
        rows = [self.row(), self.row("INCONCLUSIVE", False)]
        rows[1]["repeat"] = 1
        cell = aggregate_cells(rows)[0]
        self.assertEqual(
            (
                cell["n"],
                cell["PASS"],
                cell["VIOLATION"],
                cell["INCONCLUSIVE"],
                cell["invalid_scenario"],
            ),
            (2, 1, 0, 1, 1),
        )

    def test_missing_verdict_is_error(self):
        row = self.row()
        row["observed"] = {}
        with self.assertRaises(ValueError):
            aggregate_cells([row])

    def test_duplicate_trial_is_error(self):
        with self.assertRaises(ValueError):
            aggregate_cells([self.row(), self.row()])

    def test_confusion_keeps_inconclusive_reference(self):
        rows = [self.row("INCONCLUSIVE")]
        table = confusion(rows, lambda row: "PASS")
        self.assertEqual(len(table), 9)
        self.assertEqual(
            next(
                x["count"]
                for x in table
                if x["reference"] == "INCONCLUSIVE" and x["prediction"] == "PASS"
            ),
            1,
        )

    def test_canonical_hash_representation(self):
        import hashlib

        self.assertEqual(canonical_hash({"b": 1, "a": 2}), canonical_hash({"a": 2, "b": 1}))
        self.assertNotEqual(
            canonical_hash({"b": 1, "a": 2}), hashlib.sha256(b'{"b": 1, "a": 2}').hexdigest()
        )

    def test_bad_hash_rejected(self):
        with self.assertRaises(ValueError):
            verify_hash(__file__, "0" * 64)


class TimelineTests(unittest.TestCase):
    def evidence(self):
        return {
            "server_capture": {
                "events": [
                    {
                        "seq": 0,
                        "monotonic_ns": 100,
                        "connection_id": "s1",
                        "kind": "tcp_accept",
                        "details": {},
                    },
                    {
                        "seq": 1,
                        "monotonic_ns": 200,
                        "connection_id": "s1",
                        "kind": "connection_closed",
                        "details": {"plaintext_total": 0},
                    },
                ]
            }
        }

    def test_offsets_preserve_raw_time(self):
        rows = timeline_events(self.evidence())
        self.assertEqual(rows[0]["offset_ns"], 0)
        self.assertEqual(rows[1]["offset_ns"], 100)
        self.assertEqual(rows[1]["monotonic_ns"], 200)

    def test_missing_accept_rejected(self):
        e = self.evidence()
        e["server_capture"]["events"] = e["server_capture"]["events"][1:]
        with self.assertRaises(ValueError):
            timeline_events(e)

    def test_nonmonotonic_rejected(self):
        e = self.evidence()
        e["server_capture"]["events"][1]["monotonic_ns"] = 99
        with self.assertRaises(ValueError):
            timeline_events(e)


class TimelineBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.campaign = self.root / "artifacts/phase4-n30"
        self.run = self.campaign / "runs/trial"
        self.run.mkdir(parents=True)
        self.manifest = {"cases": ["reset"], "repeats": 1}
        self.write(self.campaign / "manifest.json", self.manifest)
        self.evidence = {
            "operation_id": "op",
            "allowed_group_ids": [4588],
            "server_capture": TimelineTests().evidence()["server_capture"],
            "wire": {
                "observations": [
                    {
                        "connection_id": 1,
                        "upstream_local_port": 123,
                        "group_id": 29,
                        "group": "X25519",
                        "wire_trace": {"boundary": "relay_received_before_fault_forwarding"},
                        "reset_outcomes": [],
                        "fault": {"trigger_seen": True, "action_applied": True, "error": None},
                    }
                ]
            },
        }
        self.write(self.run / "evidence.json", self.evidence)
        self.row = {
            "case_id": "reset",
            "configuration": "go-narrow",
            "repeat": 0,
            "evidence_path": "runs/trial/evidence.json",
            "scenario_validation": {"valid": True},
            "observed": {
                "safety": "VIOLATION",
                "operation_id": "op",
                "accepted_copies": 1,
                "connections": [
                    {
                        "connection_id": "s1",
                        "wire_connection_id": 1,
                        "peer_port": 123,
                        "group_id": 29,
                        "plaintext_bytes": 1,
                        "accepted_copies": 1,
                        "response_status": 200,
                        "handshake_complete": True,
                        "safety": "VIOLATION",
                    }
                ],
            },
        }
        self.binding = {
            "task": {k: self.row[k] for k in ("case_id", "configuration", "repeat")},
            "manifest_sha256": canonical_hash(self.manifest),
            "evidence_sha256": figure_data.sha256(self.run / "evidence.json"),
        }
        self.freeze_binding()

    def write(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def freeze_binding(self):
        self.write(self.run / "repeat-binding.json", self.binding)
        self.row["binding_sha256"] = figure_data.sha256(self.run / "repeat-binding.json")
        self.write(self.campaign / "results.json", [self.row])
        self.write(
            self.campaign / "independent-integrity-check.json",
            {
                "results_sha256": figure_data.sha256(self.campaign / "results.json"),
                "manifest_sha256": canonical_hash(self.manifest),
            },
        )

    def generate(self):
        return figure_data.generate_timeline(self.root, self.root / "output", plots=False)

    def test_valid_binding_accepted(self):
        self.assertEqual(self.generate()["operation_id"], "op")

    def test_changed_timestamp_rejected(self):
        self.evidence["server_capture"]["events"][1]["monotonic_ns"] += 1
        self.write(self.run / "evidence.json", self.evidence)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.generate()

    def test_changed_binding_bytes_rejected(self):
        with (self.run / "repeat-binding.json").open("a") as stream:
            stream.write(" ")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.generate()

    def test_wrong_bound_task_rejected(self):
        self.binding["task"]["repeat"] = 1
        self.freeze_binding()
        with self.assertRaisesRegex(ValueError, "task mismatch"):
            self.generate()

    def test_wrong_bound_manifest_rejected(self):
        self.binding["manifest_sha256"] = "0" * 64
        self.freeze_binding()
        with self.assertRaisesRegex(ValueError, "manifest.*mismatch"):
            self.generate()

    def test_changed_manifest_rejected(self):
        self.write(self.campaign / "manifest.json", {"cases": ["different"]})
        with self.assertRaisesRegex(ValueError, "manifest.*mismatch"):
            self.generate()


if __name__ == "__main__":
    unittest.main()
