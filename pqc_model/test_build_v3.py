"""Cached toolchains must match the archive whose digest was verified."""

import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.build_phase3 import extract_checked


class BuildV3Tests(unittest.TestCase):
    def test_cache_changes_and_extra_libraries_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive = root / "tool.zip"
            target = root / "out"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("go/bin/go.exe", b"official fixture")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            extract_checked(archive, target, digest)
            extract_checked(archive, target, digest)
            (target / "go/bin/go.exe").write_bytes(b"changed cache")
            with self.assertRaises(ValueError):
                extract_checked(archive, target, digest)
            (target / "go/bin/go.exe").write_bytes(b"official fixture")
            (target / "go/bin/injected.dll").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                extract_checked(archive, target, digest)

    def test_traversal_member_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive = root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("../escape", b"bad")
            with self.assertRaises(ValueError):
                extract_checked(
                    archive, root / "out", hashlib.sha256(archive.read_bytes()).hexdigest()
                )
            self.assertFalse((root / "escape").exists())
