"""Offline path syntax is portable; live CA checks remain host-local."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import policy
from .test_contract_v1 import golden_case


class PortableCAPathTests(unittest.TestCase):
    def registry(self, path):
        registry = golden_case()["bundle"]["registry"]
        registry["endpoints"][0]["ca_path"] = path
        return registry

    def test_offline_accepts_foreign_absolute_paths_without_filesystem_access(self):
        for path in (
            "C:/offline-fixtures/ca.pem",
            r"C:\offline-fixtures\ca.pem",
            "/offline-fixtures/ca.pem",
        ):
            with self.subTest(path=path):
                source = self.registry(path)
                original_hash = policy.canonical_hash(source)
                with (
                    patch.object(Path, "resolve", side_effect=AssertionError("offline resolve")),
                    patch.object(Path, "is_file", side_effect=AssertionError("offline stat")),
                    patch.object(Path, "read_bytes", side_effect=AssertionError("offline read")),
                ):
                    try:
                        result = policy.validate_registry(source, check_files=False)
                    except ValueError as exc:
                        self.fail(f"valid archived absolute path rejected: {exc}")
                self.assertEqual(result, source)
                self.assertEqual(result["endpoints"][0]["ca_path"], path)
                self.assertEqual(policy.canonical_hash(result), original_hash)

    def test_offline_rejects_relative_drive_relative_and_parent_traversal(self):
        for path in (
            "ca.pem",
            "fixtures/ca.pem",
            "C:ca.pem",
            r"\fixtures\ca.pem",
            "/offline/../ca.pem",
            "C:/offline/../ca.pem",
            r"C:\offline\..\ca.pem",
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                policy.validate_registry(self.registry(path))

    def test_live_foreign_path_fails_closed(self):
        foreign = "/offline-fixtures/ca.pem" if os.name == "nt" else "C:/offline-fixtures/ca.pem"
        with self.assertRaises(ValueError):
            policy.validate_registry(self.registry(foreign), check_files=True)

    def test_live_checks_native_ca_bytes_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "ca.pem"
            path.write_bytes(b"local trust fixture")
            registry = self.registry(str(path))
            registry["endpoints"][0]["ca_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            # Keep the single endpoint under test, so other archived paths do not participate.
            registry["endpoints"] = registry["endpoints"][:1]
            self.assertEqual(policy.validate_registry(registry, check_files=True), registry)
            path.write_bytes(b"changed trust fixture")
            with self.assertRaises(ValueError):
                policy.validate_registry(registry, check_files=True)
