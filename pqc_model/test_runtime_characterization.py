"""Offline differential checks for runtime orchestration and cleanup contracts."""

import hashlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from . import runtime_v3
from .operation import Operation


class RuntimeCharacterizationTests(unittest.TestCase):
    def execute(self, module, operation, scenario, stack="go", profile="default"):
        calls = []
        server = MagicMock(server_port=12345, capability_events=[])
        server.capture_snapshot.return_value = dict(events=[], complete=False)
        relay = MagicMock(port=12346, observations=[])

        def close(name):
            calls.append(name)
            if scenario == name + "_interrupt":
                raise KeyboardInterrupt("close interruption")
            if scenario == name + "_zero":
                return 0
            if scenario == name + "_none":
                return None
            if scenario == name + "_raise":
                raise RuntimeError("close failure")
            return scenario != name + "_false"

        relay.close.side_effect = lambda: close("relay")
        server.close.side_effect = lambda: close("server")
        if scenario == "start_failure":
            relay.start.side_effect = RuntimeError("start failure")
        spawn_error = {
            "timeout": subprocess.TimeoutExpired(["client"], 30, output=b"\xff", stderr=b"err"),
            "spawn_failure": OSError("spawn failure"),
        }.get(scenario)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(module, "_environment", return_value={}),
                patch.object(
                    module,
                    "make_certificates",
                    return_value=(root / "ca", root / "cert", root / "key"),
                ),
                patch.object(module, "SequenceServer", return_value=server),
                patch.object(module, "SequenceRelay", return_value=relay),
                patch.object(module.time, "monotonic_ns", side_effect=[10, 20, 30]),
                patch.object(module.uuid, "uuid4", return_value=SimpleNamespace(hex="run")),
                patch.object(
                    module.subprocess,
                    "run",
                    side_effect=spawn_error,
                    return_value=SimpleNamespace(returncode=0, stdout=b"out", stderr=b"err"),
                ),
            ):
                error = None
                try:
                    module.run_case(
                        dict(script=["S"], cap_profile="stable-both"),
                        dict(stack=stack, command=["/fixture/client"], profile=profile),
                        root / "output",
                        operation=operation,
                    )
                except (RuntimeError, KeyboardInterrupt) as exc:
                    error = (type(exc).__name__, str(exc))
            files = {p.name: json.loads(p.read_text()) for p in (root / "output").glob("*.json")}
            config = root / "output/client.config"
            if config.exists():
                files["client.config"] = config.read_text(encoding="utf-8")
            if "artifacts.json" in files:
                manifest = files["artifacts.json"]
                for name, digest in manifest.items():
                    self.assertEqual(
                        digest, hashlib.sha256((root / "output" / name).read_bytes()).hexdigest()
                    )
                files["artifacts.json"] = sorted(manifest)
            # The CA argument is the only temporary-directory-dependent output.
            normalized = json.dumps(files, sort_keys=True).replace(str(root), "ROOT")
            return error, calls, normalized

    def test_original_and_refactor_match_exception_cleanup_and_outputs(self):
        baseline = (
            Path(__file__).parents[1] / "docs/working-model-2026-12-14/runtime/runtime_v3_before.py"
        )
        spec = importlib.util.spec_from_file_location("pqc_model._runtime_v3_baseline", baseline)
        original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        operation = Operation.create()
        scenarios = (
            "success",
            "timeout",
            "spawn_failure",
            "relay_false",
            "server_false",
            "relay_raise",
            "server_raise",
            "start_failure",
            "relay_zero",
            "server_none",
            "relay_interrupt",
        )
        for stack, profile in (
            ("go", "default"),
            ("java", "retry"),
            ("curl", "curl-default-retries"),
            ("curl", "curl-retry"),
            ("curl", "curl-retry-all-errors"),
        ):
            for scenario in scenarios:
                with self.subTest(stack=stack, profile=profile, scenario=scenario):
                    expected = self.execute(original, operation, scenario, stack, profile)
                    actual = self.execute(runtime_v3, operation, scenario, stack, profile)
                    self.assertEqual(actual, expected)
                    self.assertEqual(
                        actual[1],
                        ["relay"] if scenario == "relay_interrupt" else ["relay", "server"],
                    )
