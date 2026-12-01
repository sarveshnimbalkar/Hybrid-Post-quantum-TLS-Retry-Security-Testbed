"""Freeze the three experiment sources before executing them in a separate process."""
import hashlib
import json
import pathlib
import subprocess
import sys
import uuid

root = pathlib.Path(__file__).resolve().parent
out = root / 'pqc-hardened-runs' / uuid.uuid4().hex
source = out / 'source'
source.mkdir(parents=True)
hashes = {}
for name in ('pqc_hardened_pilot.py', 'pqc_evidence.py', 'pqc_wire.py'):
    data = (root / name).read_bytes()
    (source / name).write_bytes(data)
    hashes[name] = hashlib.sha256(data).hexdigest()
(out / 'snapshot.json').write_text(json.dumps({'sha256': hashes}, indent=2), encoding='utf-8')
try:
    result = subprocess.run([sys.executable, str(source / 'pqc_hardened_pilot.py'), '--output', str(out)],
                            capture_output=True, text=True, timeout=150)
    (out / 'runner.stdout.log').write_text(result.stdout, encoding='utf-8')
    (out / 'runner.stderr.log').write_text(result.stderr, encoding='utf-8')
    print(result.stdout)
    print(result.stderr, file=sys.stderr)
    print('Frozen output:', out)
    raise SystemExit(result.returncode)
except subprocess.TimeoutExpired as exc:
    (out / 'manifest.json').write_text(json.dumps({'status': 'inconclusive',
        'reason': 'experiment process exceeded runner deadline'}, indent=2), encoding='utf-8')
    raise
