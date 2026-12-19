"""Offline contracts for the standalone ordinary TCP checker."""

import json
import socket
import struct
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools.platform_checks import check


class PlatformCheckTests(unittest.TestCase):
    def test_windows_and_posix_jdk_layouts_with_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "JDK with spaces"
            (home / "bin").mkdir(parents=True)
            for windows, suffix in ((False, ""), (True, ".exe")):
                expected = []
                for name in ("java", "javac"):
                    path = home / "bin" / (name + suffix)
                    path.write_bytes(b"fixture")
                    expected.append(path.absolute())
                self.assertEqual(check.discover(home, windows=windows), tuple(expected))

    def test_mixed_jdk_paths_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name / name for name in ("java", "javac")]
            for path in paths:
                path.parent.mkdir()
                path.touch()
            with (
                patch.object(check.shutil, "which", side_effect=[str(p) for p in paths]),
                self.assertRaisesRegex(ValueError, "share a bin"),
            ):
                check.discover(None, windows=False)

    def test_python_echo_preserves_empty_binary_and_utf8_bytes(self):
        for payload in check.PAYLOADS:
            with self.subTest(size=len(payload)), socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                listener.listen(1)
                listener.settimeout(2)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(check.python_echo, listener, payload)
                    with socket.create_connection(listener.getsockname(), timeout=2) as conn:
                        conn.sendall(struct.pack("!I", len(payload)) + payload)
                        conn.shutdown(socket.SHUT_WR)
                        self.assertEqual(check.frame(conn), payload)
                        self.assertEqual(conn.recv(1), b"")
                    future.result(timeout=2)

    def test_missing_jdk_fails_and_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "new-result"
            result = check.run(output, Path(directory) / "missing-jdk")
            self.assertFalse(result["passed"])
            self.assertTrue(result["errors"])
            self.assertTrue(result["source_unchanged"])
            saved = (output / "result.json").read_bytes()
            self.assertFalse(json.loads(saved)["passed"])
            with self.assertRaises(FileExistsError):
                check.run(output, None)
            self.assertEqual((output / "result.json").read_bytes(), saved)

    def test_cleanup_kills_unresponsive_child_and_closes_streams(self):
        process = MagicMock()
        process.poll.return_value = None
        process.wait.side_effect = [subprocess.TimeoutExpired(["fixture"], 2), 0]
        check.stop(process)
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
        process.stdout.close.assert_called_once()
        process.stderr.close.assert_called_once()

    def test_early_server_exit_preserves_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            process = MagicMock()
            process.poll.return_value = 1
            process.communicate.return_value = ("", "startup failed")
            with self.assertRaisesRegex(RuntimeError, "startup failed"):
                check.await_port(Path(directory) / "port.txt", process)

    def test_atomic_json_does_not_leave_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.json"
            check.write_json(path, dict(passed=False))
            self.assertEqual(json.loads(path.read_text()), dict(passed=False))
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_ready_file_retries_transient_windows_sharing_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "port.txt"
            path.write_text("1234\n", encoding="ascii")
            process = MagicMock()
            process.poll.return_value = None
            with (
                patch.object(Path, "read_text", side_effect=[PermissionError("sharing"), "1234\n"]),
                patch.object(check.time, "sleep"),
            ):
                self.assertEqual(check.await_port(path, process), 1234)
