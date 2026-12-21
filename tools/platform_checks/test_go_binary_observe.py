"""Offline binary-retention contracts; no live TLS or process faults."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import FrameType, SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

from tools.platform_checks import existing_clients as clients
from tools.platform_checks import go_binary_observe as capture
from tools.platform_checks import go_shutdown


def prepare_frame() -> FrameType:
    return cast(
        FrameType,
        SimpleNamespace(f_code=clients.prepare.__code__, f_locals={"kind": "go"}),
    )


class BinaryRetentionTests(unittest.TestCase):
    def test_exact_snapshot_leaves_original_unchanged(self) -> None:
        with tempfile.TemporaryDirectory(prefix="binary retention ") as directory:
            root = Path(directory)
            source = root / "original.exe"
            source.write_bytes(b"synthetic binary fixture")
            target = root / "retained"
            target.mkdir()
            recorder = capture.BinaryRecorder(target)
            recorder.profile(prepare_frame(), "return", (source, {}))
            self.assertEqual(source.read_bytes(), (target / source.name).read_bytes())
            self.assertEqual(
                recorder.receipt["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest()
            )
            self.assertEqual(recorder.errors, [])
            recorder.profile(prepare_frame(), "return", (source, {}))
            self.assertEqual(recorder.count, 2)
            self.assertIn("exactly one", recorder.errors[0])

    def test_existing_snapshot_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "client.exe"
            source.write_bytes(b"source")
            target = root / "retained"
            target.mkdir()
            (target / source.name).write_bytes(b"keep")
            recorder = capture.BinaryRecorder(target)
            recorder.profile(prepare_frame(), "return", (source, {}))
            self.assertTrue(recorder.errors)
            self.assertFalse(recorder.receipt)
            self.assertEqual((target / source.name).read_bytes(), b"keep")

    def test_exception_return_is_a_diagnostic_failure(self) -> None:
        recorder = capture.BinaryRecorder(Path("unused"))
        recorder.profile(prepare_frame(), "return", None)
        self.assertEqual(recorder.count, 1)
        self.assertTrue(recorder.errors)
        self.assertFalse(recorder.receipt)

    def test_unrelated_return_is_ignored(self) -> None:
        recorder = capture.BinaryRecorder(Path("unused"))
        frame = cast(
            FrameType, SimpleNamespace(f_code=prepare_frame.__code__, f_locals={"kind": "go"})
        )
        recorder.profile(frame, "return", (Path("unused.exe"), {}))
        self.assertEqual(recorder.count, 0)

    def test_original_failure_summary_and_profile_are_preserved(self) -> None:
        summary = {"all_clean": False, "strict_passed": 11, "endpoint_errors": 1}
        previous = sys.getprofile()

        def sentinel(frame: FrameType, event: str, arg: Any) -> None:
            pass

        try:
            sys.setprofile(sentinel)
            with (
                tempfile.TemporaryDirectory() as directory,
                patch.object(go_shutdown, "run", return_value=summary),
            ):
                result = capture.run(Path(directory) / "result", None, None)
                self.assertIs(result["normal_summary"], summary)
                self.assertFalse(result["snapshot_accepted"])
                self.assertIs(sys.getprofile(), sentinel)
        finally:
            sys.setprofile(previous)

    def test_original_exception_restores_profile(self) -> None:
        previous = sys.getprofile()
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(go_shutdown, "run", side_effect=RuntimeError("fixture failure")),
        ):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                capture.run(Path(directory) / "result", None, None)
            self.assertIs(sys.getprofile(), previous)


if __name__ == "__main__":
    unittest.main()
