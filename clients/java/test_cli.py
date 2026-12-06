"""Offline subprocess checks: these inputs must be rejected before networking."""
import base64
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / 'artifacts/toolchains/jdk-25.0.5.0.3/bin/java.exe'


class JavaCliTests(unittest.TestCase):
    def invoke(self, *, groups='H', profile='default', payload=None, extra=()):
        op = 'a' * 32
        if payload is None:
            payload = json.dumps({'operation_id': op, 'message': 'offline fixture'}).encode()
        envelope = json.dumps({'payload_b64': base64.b64encode(payload).decode()})
        return subprocess.run(
            [str(JAVA), '-cp', str(ROOT/'artifacts/java-classes'), 'Phase3Client',
             '--port', '4433', '--ca', str(ROOT/'artifacts/does-not-exist.pem'),
             '--operation', op, '--groups', groups, '--profile', profile, *extra],
            input=envelope, text=True, capture_output=True, timeout=10)

    def test_guard_rejects_classical_offer_before_loading_ca_or_connecting(self):
        result = self.invoke(groups='H,C', profile='guarded')
        self.assertEqual(result.returncode, 1, result.stderr)
        record = json.loads(result.stdout)
        self.assertTrue(record['guard_blocked'])
        self.assertEqual(record['attempts'], [])

    def test_operation_mismatch_is_input_error_without_connections(self):
        result = self.invoke(payload=b'{"operation_id":"wrong"}')
        self.assertEqual(result.returncode, 2, result.stderr)
        record = json.loads(result.stdout)
        self.assertEqual(record['attempts'], [])
        self.assertIn('operation_id', record['error'])

    def test_unknown_cli_option_never_connects(self):
        result = self.invoke(extra=('--host', 'example.com'))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)['attempts'], [])

    def test_missing_ca_is_setup_error_without_attempt_record(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)['attempts'], [])


if __name__ == '__main__':
    unittest.main()
