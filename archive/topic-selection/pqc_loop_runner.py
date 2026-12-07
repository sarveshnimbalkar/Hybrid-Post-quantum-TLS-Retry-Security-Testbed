"""Freeze experiment sources and tool discovery before executing a separate process."""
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
repository = root.parents[1]
for name in ('topic-selection/pqc_hardened_pilot.py', 'topic-selection/pqc_evidence.py',
             'topic-selection/pqc_wire.py', 'pqc_model/__init__.py', 'pqc_model/toolchain.py'):
    input_path = (root / pathlib.Path(name).name if name.startswith('topic-selection/')
                  else repository / name)
    data = input_path.read_bytes()
    destination = source / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    hashes[name] = hashlib.sha256(data).hexdigest()
(out / 'snapshot.json').write_text(json.dumps({'sha256': hashes}, indent=2), encoding='utf-8')
try:
    result = subprocess.run([sys.executable, str(source / 'topic-selection/pqc_hardened_pilot.py'), '--output', str(out)],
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
