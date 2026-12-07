"""Relocations must preserve active imports and the actual runtime source hashes."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import demo, fixtures_v1, recovery
from .evaluate_v3 import source_fingerprints

ROOT = Path(__file__).resolve().parents[1]


class LayoutTests(unittest.TestCase):
    def test_wire_loaders_use_active_package_copy(self):
        module = fixtures_v1.load_wire_module()
        self.assertEqual(Path(module.__file__).resolve(), ROOT / "pqc_model/wire.py")
        self.assertEqual(demo.load_relay().__module__, "pqc_model.wire")

    def test_recovery_compatibility_exports_actual_contrib_implementation(self):
        from contrib.recovery import consent

        self.assertIs(recovery.RecoveryManager, consent.RecoveryManager)
        self.assertIs(recovery.CLIApprovalProvider, consent.CLIApprovalProvider)
        self.assertEqual(recovery.TTL_NS, consent.TTL_NS)

    def test_runtime_provenance_includes_contrib_implementation(self):
        implementation = ROOT / "contrib/recovery/consent.py"
        self.assertTrue(implementation.is_file())
        expected = hashlib.sha256(implementation.read_bytes()).hexdigest()
        self.assertIn(implementation, demo.runtime_source_paths())
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "tool"
            binary.write_bytes(b"test binary")
            with patch.object(fixtures_v1.subprocess, "run") as run:
                run.return_value.stdout = "test version"
                environment = fixtures_v1._environment(binary, binary, 0)
        self.assertEqual(environment["source_hashes"]["contrib/recovery/consent.py"], expected)
        self.assertEqual(source_fingerprints([])[str(implementation.resolve())], expected)
        self.assertNotIn(str(ROOT / "topic-selection/pqc_wire.py"), source_fingerprints([]))
