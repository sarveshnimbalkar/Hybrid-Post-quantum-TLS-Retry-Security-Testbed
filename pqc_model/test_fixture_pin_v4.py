import hashlib
import tempfile
import unittest
from pathlib import Path

from .fixture_pin_v4 import collect_fingerprints


class FixturePinTests(unittest.TestCase):
    def test_colocated_dll_change_and_deletion_change_pin(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "python.exe"
            executable.write_bytes(b"python")
            library = root / "TLS.DLL"
            library.write_bytes(b"first")
            initial = collect_fingerprints([executable], [root], windows=True)
            library.write_bytes(b"second")
            changed = collect_fingerprints([executable], [root], windows=True)
            self.assertNotEqual(initial, changed)
            library.unlink()
            removed = collect_fingerprints([executable], [root], windows=True)
            self.assertNotEqual(changed, removed)
            self.assertNotIn(str(library.resolve()), removed)

    def test_required_module_missing_is_error(self):
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with tempfile.TemporaryDirectory() as directory:  # noqa: SIM117
            with self.assertRaises(FileNotFoundError):
                collect_fingerprints([Path(directory) / "_ssl.pyd"], [], windows=True)

    def test_pyd_included_but_unrelated_files_and_nested_dll_not_included(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            module = root / "_socket.pyd"
            module.write_bytes(b"socket")
            (root / "notes.txt").write_text("not executable")
            (root / "nested").mkdir()
            (root / "nested" / "other.dll").write_bytes(b"outside scope")
            result = collect_fingerprints([], [root], windows=True)
            self.assertEqual(result, {str(module.resolve()): hashlib.sha256(b"socket").hexdigest()})

    def test_non_windows_does_not_claim_colocated_library_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "python"
            executable.write_bytes(b"executable")
            (root / "extra.dll").write_bytes(b"library")
            result = collect_fingerprints([executable], [root], windows=False)
            self.assertEqual(list(result), [str(executable.resolve())])


if __name__ == "__main__":
    unittest.main()
