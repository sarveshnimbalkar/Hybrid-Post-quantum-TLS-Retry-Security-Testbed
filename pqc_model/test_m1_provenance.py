"""M1 file imports bind embedded JSON to the exact source bytes being hashed."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from .evidence_v1 import adapt_m1, assess


class M1ProvenanceTests(unittest.TestCase):
    def test_file_cannot_be_paired_with_a_different_embedded_record(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            path.write_bytes(b'{"operation_id":"source"}')
            with self.assertRaises(ValueError):
                adapt_m1({"operation_id": "different"}, path)

    def test_pretty_source_preserves_exact_byte_hash_and_detached_record(self):
        raw = b'{\n  "nested": {"received": true},\n  "operation_id": "source"\n}\n'
        record = {"operation_id": "source", "nested": {"received": True}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            path.write_bytes(raw)
            imported = adapt_m1(record, path)
            self.assertEqual(imported["raw_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(imported["source_path"], str(path.resolve()))
            self.assertEqual(imported["raw"], record)
            self.assertEqual(path.read_bytes(), raw)
            record["nested"]["received"] = False
            self.assertTrue(imported["raw"]["nested"]["received"])
            self.assertEqual(imported["schema"], "m1-import/v1")
            self.assertEqual(imported["coverage"], "body_only")
            self.assertEqual(assess(imported)["safety"], "INCONCLUSIVE")

    def test_json_boolean_integer_and_float_are_not_interchangeable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            path.write_bytes(b'{"value":1}')
            for record in ({"value": True}, {"value": 1.0}):
                with self.subTest(record=record), self.assertRaises(ValueError):
                    adapt_m1(record, path)
            self.assertEqual(adapt_m1({"value": 1}, path)["raw"], {"value": 1})

    def test_malformed_or_nonfinite_file_is_not_an_imported_record(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            for raw, record in ((b"not JSON", {}), (b'{"value":NaN}', {"value": float("nan")})):
                path.write_bytes(raw)
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    adapt_m1(record, path)


if __name__ == "__main__":
    unittest.main()
