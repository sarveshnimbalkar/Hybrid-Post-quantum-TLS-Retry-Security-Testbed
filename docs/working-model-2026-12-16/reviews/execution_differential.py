"""Offline independent mutation differential against saved original."""
import copy
import importlib.util
from pathlib import Path
from pqc_model.execution_v3 import validate_execution
from pqc_model.test_execution_v3 import fixture
root = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('original_execution', root / 'docs/working-model-2026-12-14/execution-before.py')
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)

def paths(value, prefix=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield prefix + (key,)
            yield from paths(item, prefix + (key,))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield prefix + (index,)
            yield from paths(item, prefix + (index,))

def result(function, pair):
    before = copy.deepcopy(pair)
    try:
        answer = ('return', function(*pair))
    except Exception as exc:
        answer = ('exception', type(exc).__name__, str(exc))
    assert pair == before
    return answer

count = 0
for script in [('S',), ('R',), ('D',), ('5',), ('R', 'D', 'S')]:
    pair = list(fixture(script))
    for path in list(paths(pair)):
        for replacement in [None, False, 0, -1, 65536, '', 'x', [], {}, [None]]:
            mutated = copy.deepcopy(pair)
            target = mutated
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = replacement
            assert result(original.validate_execution, mutated) == result(validate_execution, mutated), (script, path, replacement)
            count += 1
print(f'{count} exact mutation comparisons passed; input mutation checked')
