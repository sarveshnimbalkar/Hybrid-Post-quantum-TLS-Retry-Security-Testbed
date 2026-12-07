"""Phase 3 configuration tests do not claim observed retry behavior."""

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import clients_v3 as clients


class ClientConfigV3Tests(unittest.TestCase):
    def args(self, profile="curl-default-retries", **overrides):
        root = Path(tempfile.gettempdir()).resolve()
        params = dict(
            curl=root / "tools/curl",
            profile=profile,
            port=4433,
            ca=root / "certs/ca.pem",
            operation_id="a" * 32,
            payload=b"@synthetic\nbody",
            groups=("X25519MLKEM768",),
        )
        params.update(overrides)
        return clients.curl_command(**params)

    def test_three_profiles_have_distinct_retry_controls(self):
        stock = self.args()
        retry = self.args("curl-retry")
        all_errors = self.args("curl-retry-all-errors")
        self.assertNotIn("--retry", stock)
        self.assertNotIn("--retry-all-errors", retry)
        self.assertEqual(retry[retry.index("--retry") + 1], "2")
        self.assertIn("--retry-all-errors", all_errors)
        self.assertEqual(stock[1], "-q")

    def test_payload_is_owned_and_never_an_at_file(self):
        args = self.args()
        encoded = args[args.index("--variable") + 1].split("=", 1)[1]
        self.assertEqual(base64.b64decode(encoded), b"@synthetic\nbody")
        self.assertEqual(args[args.index("--expand-data-raw") + 1], "{{pqc_payload:64dec}}")
        self.assertNotIn("--data-binary", args)

    def test_explicit_loopback_and_authentication(self):
        args = self.args()
        self.assertIn("localhost:4433:127.0.0.1", args)
        self.assertIn("https://localhost:4433/operations/" + "a" * 32, args)
        self.assertNotIn("--insecure", args)
        self.assertEqual(args[args.index("--proto") + 1], "=https")
        self.assertEqual(args[args.index("--noproxy") + 1], "*")

    def test_invalid_inputs_rejected(self):
        for changes in [
            dict(port=True),
            dict(port=0),
            dict(port=65536),
            dict(operation_id="../escape"),
            dict(payload=b"x\0y"),
            dict(payload="text"),
            dict(groups=("unknown",)),
            dict(groups=("X25519", "X25519")),
            dict(groups=()),
            dict(ca=Path("relative.pem")),
            dict(curl=Path("curl")),
            dict(profile="unrestricted"),
            dict(ca=Path("/bad\nca")),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.args(**changes)

    def test_inventory_has_no_behavior_or_eligibility_claim(self):
        with patch.object(clients.shutil, "which", return_value=None):
            result = clients.inventory()
        self.assertEqual(result["schema"], "client-inventory/v3")
        self.assertTrue(all(r["state"] == "missing" for r in result["tools"]))
        self.assertEqual(result["admitted_stacks"], [])

    def test_failed_or_timed_out_version_is_not_available(self):
        import subprocess

        with (
            patch.object(clients.shutil, "which", return_value="/tool"),
            patch.object(
                clients.subprocess, "run", side_effect=subprocess.TimeoutExpired("version", 5)
            ),
        ):
            result = clients.inventory()
        self.assertTrue(all(r["state"] == "probe_failed" for r in result["tools"]))
        self.assertTrue(all(r["group_capability"] == "not_probed" for r in result["tools"]))

    def test_version_output_is_bounded_and_capture_has_no_shell(self):
        import subprocess

        with (
            patch.object(clients.shutil, "which", return_value="/tool"),
            patch.object(
                clients.subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, b"x" * 9000, b""),
            ) as run,
        ):
            result = clients.inventory()
        self.assertTrue(all(len(r["version_output"]) <= 4096 for r in result["tools"]))
        self.assertTrue(all(c.kwargs.get("shell", False) is False for c in run.call_args_list))
        self.assertEqual(result["admitted_stacks"], [])
