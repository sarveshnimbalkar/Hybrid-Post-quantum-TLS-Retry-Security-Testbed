"""The legacy launcher must execute its complete frozen dependency snapshot."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FrozenRunnerTests(unittest.TestCase):
    def test_frozen_dependency_runs_without_live_source_or_pythonpath(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = root / 'archive/topic-selection'
            legacy.mkdir(parents=True)
            package = root / 'pqc_model'
            package.mkdir()
            for name in ('pqc_loop_runner.py', 'pqc_hardened_pilot.py', 'pqc_evidence.py', 'pqc_wire.py'):
                (legacy / name).write_bytes((ROOT / 'archive/topic-selection' / name).read_bytes())
            for name in ('__init__.py', 'toolchain.py'):
                (package / name).write_bytes((ROOT / 'pqc_model' / name).read_bytes())
            original_toolchain = (package / 'toolchain.py').read_bytes()
            # Intercept only experiment execution: test actual frozen pilot imports in
            # a separate isolated interpreter, without needing live TLS binaries.
            wrapper = r'''import pathlib, runpy, subprocess, sys
real_run = subprocess.run
launcher = pathlib.Path(sys.argv[1])
def probe(command, **kwargs):
    (launcher.parent.parents[1] / 'pqc_model/toolchain.py').write_text('raise RuntimeError("mutable source imported")')
    code = 'import runpy,sys; runpy.run_path(sys.argv[1]); import pqc_model.toolchain as t; print(t.__file__)'
    return real_run([sys.executable, '-I', '-B', '-c', code, command[1]], **kwargs)
subprocess.run = probe
runpy.run_path(str(launcher), run_name='__main__')
'''
            env = dict(os.environ)
            env.pop('PYTHONPATH', None)
            result = subprocess.run([sys.executable, '-B', '-c', wrapper, str(legacy / 'pqc_loop_runner.py')],
                                    cwd=directory, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            run = next((legacy / 'pqc-hardened-runs').iterdir())
            snapshot = json.loads((run / 'snapshot.json').read_text())['sha256']
            self.assertIn('pqc_model/toolchain.py', snapshot)
            self.assertEqual(snapshot['pqc_model/toolchain.py'], hashlib.sha256(original_toolchain).hexdigest())
            for name, digest in snapshot.items():
                self.assertEqual(hashlib.sha256((run / 'source' / name).read_bytes()).hexdigest(), digest)
            self.assertIn(str(run / 'source' / 'pqc_model' / 'toolchain.py'), result.stdout)


if __name__ == '__main__':
    unittest.main()
