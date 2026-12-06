"""Explicit single-connection capability/closure checks; no retry campaign.

Run manually with the project's PQC-capable Python/OpenSSL environment.
Each test creates a synthetic loopback server and one client connection.
"""
import json
import os
from pathlib import Path
import sys
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
CLASSES = Path(os.environ.get('JAVA_TEST_CLASSPATH', str(ROOT/'artifacts/java-classes'))).resolve()
sys.path.insert(0, str(ROOT))
from pqc_model.runtime_v3 import run_case


class JavaCapabilityTests(unittest.TestCase):
    def probe(self, group, group_id):
        output = ROOT/'artifacts/java-capability-tests'/uuid.uuid4().hex
        result = run_case(
            dict(case_id='single-connection-capability', script=['S'], cap_profile='stable-both'),
            dict(name='java-default', stack='java', profile='default', groups=[group],
                 command=[str(ROOT/'artifacts/toolchains/jdk-25.0.5.0.3/bin/java.exe'),
                          '-cp', str(CLASSES), 'Phase3Client']),
            output, allowed_group_ids=(4588, 29))
        evidence, verdict = result['envelope'], result['verdict']
        self.assertEqual(verdict['safety'], 'PASS', str(output))
        self.assertEqual(verdict['completion'], 'completed', str(output))
        self.assertEqual(verdict['accepted_copies'], 1)
        self.assertEqual(verdict['tcp_accepts'], 1)
        self.assertEqual(len(evidence['wire']['observations']), 1)
        wire = evidence['wire']['observations'][0]
        self.assertEqual(wire['errors'], [], str(output))
        self.assertEqual(wire['group_id'], group_id)
        self.assertEqual(wire['client_hellos'][0]['supported_groups'], [group_id])
        self.assertTrue(evidence['cleanup_ok'])
        client = json.loads(evidence['client_invocations'][0]['stdout'])
        self.assertEqual(len(client['attempts']), 1)
        self.assertEqual(client['attempts'][0]['status'], 200)
        print(f'{group}: {output}', flush=True)

    def test_hybrid_single_connection_drains_peer_close_without_relay_errors(self):
        self.probe('H', 4588)

    def test_classical_single_connection_drains_peer_close_without_relay_errors(self):
        self.probe('C', 29)


if __name__ == '__main__':
    unittest.main()
