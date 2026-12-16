"""Differential characterization of curl config and transfer boundaries."""

import importlib.util
import pathlib
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch

from pqc_model import client

BASELINE = (
    pathlib.Path(__file__).resolve().parents[1]
    / "docs/working-model-2026-12-16/client/client.baseline.py"
)
spec = importlib.util.spec_from_file_location("client_baseline", BASELINE)
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


class TransferCharacterization(unittest.TestCase):
    def test_differential(self):
        for payload, hostname, outcome in [
            (b"{}", "localhost", "ok"),
            ("é\r\n".encode(), "localhost", "timeout"),
            (b"{}", "é", "oserror"),
            (b"{}", "bad\r\nhost", "ok"),
            (b"\0", "localhost", "ok"),
            (b"{}", "localhost", "partial"),
        ]:
            with (
                self.subTest(payload=payload, hostname=hostname, outcome=outcome),
                tempfile.TemporaryDirectory() as directory,
            ):
                output = pathlib.Path(directory)

                def run(module, output=output, outcome=outcome, payload=payload, hostname=hostname):
                    events = []

                    def spawn(*args, **kwargs):
                        events.append((args, kwargs))
                        if outcome == "timeout":
                            raise subprocess.TimeoutExpired(
                                args[0], 8, output=b"partial\xff", stderr=b"err\r\n"
                            )
                        if outcome == "oserror":
                            raise OSError("spawn failed")
                        (output / "response.json").write_text('{"ok":true}')
                        return types.SimpleNamespace(
                            returncode=0,
                            stdout=b'{"size":2}',
                            stderr=b"* SSL connection using TLSv1.3 / cipher / X25519MLKEM768\n",
                        )

                    original_write = pathlib.Path.write_text

                    def write(path, *args, **kwargs):
                        if outcome == "partial" and path.name == "client.stderr.log":
                            raise OSError("log failed")
                        return original_write(path, *args, **kwargs)

                    with (
                        patch.object(module.subprocess, "run", side_effect=spawn),
                        patch.object(module.time, "monotonic_ns", side_effect=[11, 22]),
                        patch.object(pathlib.Path, "write_text", write),
                    ):
                        try:
                            result = module._transfer(
                                "curl",
                                443,
                                "ca.pem",
                                types.SimpleNamespace(payload=payload, operation_id="id"),
                                output,
                                hostname,
                                "X25519MLKEM768",
                                pre_spawn=lambda: events.append("pre_spawn"),
                            )
                        except Exception as exc:
                            result = (type(exc).__name__, str(exc))
                    files = {p.name: p.read_bytes() for p in output.iterdir()}
                    for p in output.iterdir():
                        p.unlink()
                    return result, events, files

                self.assertEqual(run(baseline), run(client))


if __name__ == "__main__":
    unittest.main()
