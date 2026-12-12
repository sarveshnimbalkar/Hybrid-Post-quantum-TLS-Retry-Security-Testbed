"""Safety checks for the offline golden gate; no live toolchain required."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import check_golden as gate


class GoldenGateTests(unittest.TestCase):
    def test_artifact_integrity_detects_partial_or_rewritten_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("evidence.json", "case.json"):
                (root / name).write_bytes(b"{}")
            manifest = {
                name: hashlib.sha256(b"{}").hexdigest() for name in ("evidence.json", "case.json")
            }
            (root / "artifacts.json").write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(gate.artifacts(root), 2)
            (root / "evidence.json").write_bytes(b"{")
            with self.assertRaisesRegex(ValueError, "artifact hash differs"):
                gate.artifacts(root)

    def test_incomplete_artifact_map_cannot_certify_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "artifacts.json").write_text('{"other.json": "hash"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing artifact hash map"):
                gate.artifacts(root)

    def test_type_changes_cannot_hide_behind_python_numeric_equality(self):
        with self.assertRaisesRegex(ValueError, "reassessment differs"):
            gate.equal({"count": True}, {"count": 1}, "typed count")

    def test_object_key_order_is_irrelevant_but_reason_order_is_retained(self):
        gate.equal({"a": 1, "b": 2}, {"b": 2, "a": 1}, "keys")
        with self.assertRaises(ValueError):
            gate.equal(["first", "second"], ["second", "first"], "reasons")

    def test_path_escape_and_absolute_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative in ("../outside.json", str(root / "inside.json"), "", None):
                with self.subTest(relative=relative), self.assertRaises(ValueError):
                    gate.contained(root, relative)

    def test_partial_population_is_not_a_golden_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "results.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected 66"):
                gate.reassess(root, 66)

    def test_record_refuses_existing_golden_before_reassessment(self):
        with tempfile.TemporaryDirectory() as temporary:
            golden = Path(temporary) / "invariants.json"
            golden.write_text("original", encoding="utf-8")
            with patch("sys.argv", ["check_golden", "--record", "--golden", str(golden)]):
                with patch.object(gate, "collect") as collect, self.assertRaises(SystemExit):
                    gate.main()
                collect.assert_not_called()
            self.assertEqual(golden.read_text(encoding="utf-8"), "original")

    def test_record_cannot_create_files_in_original_campaign(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            golden = root / "new-golden.json"
            argv = ["check_golden", "--record", "--phase4", str(root), "--golden", str(golden)]
            with patch("sys.argv", argv):
                with patch.object(gate, "collect") as collect, self.assertRaises(SystemExit):
                    gate.main()
                collect.assert_not_called()
            self.assertFalse(golden.exists())


if __name__ == "__main__":
    unittest.main()
