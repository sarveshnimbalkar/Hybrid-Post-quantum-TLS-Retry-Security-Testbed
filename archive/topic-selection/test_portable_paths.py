"""Regression checks for legacy tool selection and generated Sandbox mappings."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


class PortablePathsTests(unittest.TestCase):
    def test_legacy_pilots_use_explicit_tool_from_unrelated_cwd(self):
        # A fixed installation path would send the certificate command to the wrong tool.
        for name in ('pqc_hardened_pilot.py', 'pqc_retry_pilot.py'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                destination = Path(directory) / name
                for support in (ROOT / 'archive/topic-selection').glob('*.py'):
                    (Path(directory) / support.name).write_text(support.read_text(), encoding='utf-8')
                # Keep imports available while isolating the retry pilot's existing output writes.
                env = dict(os.environ, PQC_OPENSSL=str(Path(directory) / 'custom ssl.exe'),
                           PQC_CURL=str(Path(directory) / 'custom curl.exe'),
                           PYTHONPATH=os.pathsep.join((str(ROOT / 'archive/topic-selection'), str(ROOT))))
                probe = """import json, runpy, subprocess, sys
class StopProbe(Exception): pass
def capture(command, **kwargs):
    print('CAPTURE=' + json.dumps(command)); raise StopProbe()
subprocess.run = capture
try:
    namespace = runpy.run_path(sys.argv[1])
    if 'main' in namespace: namespace['main']()
except StopProbe: pass
"""
                result = subprocess.run([sys.executable, '-B', '-c', probe, str(destination)],
                                        cwd=directory, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                command = json.loads(next(line[8:] for line in result.stdout.splitlines()
                                          if line.startswith('CAPTURE=')))
                self.assertEqual(command[0], env['PQC_OPENSSL'])

    def test_hardened_import_preserves_search_path_and_creates_no_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / 'pqc_hardened_pilot.py'
            script.write_text((ROOT / 'archive/topic-selection/pqc_hardened_pilot.py').read_text())
            probe = "import runpy, sys; before=list(sys.path); runpy.run_path(sys.argv[1]); assert sys.path == before"
            result = subprocess.run([sys.executable, '-B', '-c', probe, str(script)],
                                    cwd=directory, env=dict(os.environ, PYTHONPATH=str(ROOT)),
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [script])

    def test_generator_requires_host_paths_and_escapes_xml(self):
        with tempfile.TemporaryDirectory(prefix='sandbox & ') as directory:
            source = Path(directory) / 'source & research'
            tools = Path(directory) / 'tools'
            source.mkdir(); tools.mkdir()
            output = Path(directory) / 'offline.wsb'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'deployment/generate_sandbox.py'),
                                     '--source', str(source), '--tools', str(tools), '--output', str(output)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            config = ET.parse(output).getroot()
            self.assertEqual(config.findtext('Networking'), 'Disable')
            mappings = config.findall('MappedFolders/MappedFolder')
            self.assertEqual([m.findtext('HostFolder') for m in mappings], [str(source), str(tools)])
            self.assertEqual([m.findtext('ReadOnly') for m in mappings], ['true', 'true'])
            self.assertEqual([m.findtext('SandboxFolder') for m in mappings],
                             [r'C:\ResearchSource', r'C:\ResearchTools'])

    def test_generator_rejects_missing_host_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'offline.wsb'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'deployment/generate_sandbox.py'),
                                     '--source', str(Path(directory) / 'absent'), '--tools', directory,
                                     '--output', str(output)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
