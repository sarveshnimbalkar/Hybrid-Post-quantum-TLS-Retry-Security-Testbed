"""Seed only a metadata-log write failure; execute a real guarded local transfer."""
from pathlib import Path
from unittest import mock
import json
import tempfile
from pqc_model.controller import run_operation
from pqc_model.fixtures_v1 import OperationServices

original = Path.write_text

def fail_metadata(path, *args, **kwargs):
    if path.name == 'client.metadata.log':
        raise OSError('seeded metadata persistence failure')
    return original(path, *args, **kwargs)

with tempfile.TemporaryDirectory(prefix='pqc-audit-metadata-') as folder:
    services = OperationServices(Path(folder) / 'run', max_attempts=1)
    with mock.patch.object(Path, 'write_text', fail_metadata):
        result = run_operation({'tokens': ['HS']}, services)
    raw = json.loads((services.output / 'client-1.json').read_text())
    client = result['bundle']['attempts'][0]['client']
    print(json.dumps({
        'verdict': result['verdict'],
        'raw_error': raw.get('error'),
        'diagnostic_errors': raw['diagnostic_errors'],
        'stdout_path': client['stdout_path'],
        'stdout_path_exists': (services.output / client['stdout_path']).exists(),
        'stdout_in_manifest': any(a['path'] == client['stdout_path'] for a in result['bundle']['artifact_manifest']),
    }, indent=2))
