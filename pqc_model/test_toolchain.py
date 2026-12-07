"""Tool selection uses filesystem discovery; TLS capability is checked by callers."""

import importlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class ToolchainTests(unittest.TestCase):
    def discover(self, tool, env, platform="posix"):
        self.assertIsNotNone(
            importlib.util.find_spec("pqc_model.toolchain"), "portable discovery is missing"
        )
        module = importlib.import_module("pqc_model.toolchain")
        return module.discover_tool(tool, environ=env, platform=platform)

    def binary(self, folder, name):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic executable fixture", encoding="utf-8")
        path.chmod(0o755)
        return path

    def test_explicit_override_wins_even_when_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.binary(root, "curl")
            expected = root / "explicit-missing"
            self.assertEqual(
                self.discover("curl", {"PATH": str(root), "PQC_CURL": str(expected)}), expected
            )

    def test_native_path_discovery_for_each_tool(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("curl", "openssl"):
                expected = self.binary(root, name)
                self.assertEqual(self.discover(name, {"PATH": str(root)}), expected)

    def test_windows_prefers_msys_usr_bin_from_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            system = root / "Windows" / "System32"
            msys = root / "custom-msys" / "usr" / "bin"
            self.binary(system, "curl.exe")
            expected = self.binary(msys, "curl.exe")
            self.assertEqual(self.discover("curl", {"PATH": f"{system};{msys}"}, "nt"), expected)

    def test_windows_finds_usr_bin_sibling_of_msys_mingw_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            system = root / "Windows" / "System32"
            mingw = root / "custom-msys" / "mingw64" / "bin"
            mingw.mkdir(parents=True)
            self.binary(system, "curl.exe")
            expected = self.binary(root / "custom-msys" / "usr" / "bin", "curl.exe")
            self.assertEqual(self.discover("curl", {"PATH": f"{system};{mingw}"}, "nt"), expected)

    def test_windows_openssl_keeps_path_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = self.binary(root / "mingw64" / "bin", "openssl.exe")
            self.binary(root / "usr" / "bin", "openssl.exe")
            self.assertEqual(
                self.discover("openssl", {"PATH": f"{first.parent};{root / 'usr' / 'bin'}"}, "nt"),
                first,
            )

    def test_absent_tool_returns_nonexistent_absolute_path(self):
        path = self.discover("curl", {"PATH": ""})
        self.assertIsInstance(path, Path)
        self.assertTrue(path.is_absolute())
        self.assertFalse(path.exists())
        self.assertIn("PQC_CURL", str(path))

    def test_discovery_does_not_execute_binaries(self):
        with mock.patch("subprocess.run", side_effect=AssertionError("unexpected execution")):
            self.discover("openssl", {"PATH": ""})


if __name__ == "__main__":
    unittest.main()
