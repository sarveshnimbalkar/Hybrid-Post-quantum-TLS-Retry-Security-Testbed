"""Synthetic-only exact differential check; never reads raw evidence."""
import copy
import importlib.util
import itertools
import json
import random
from pathlib import Path

from pqc_model.execution_v3 import validate_execution
from pqc_model.test_execution_v3 import fixture

root = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("execution_before", root / "docs/working-model-2026-12-14/execution-before.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
count = 0
exceptions = 0


def compare(pair):
    global count, exceptions
    outcomes = []
    for function in (original.validate_execution, validate_execution):
        arguments = copy.deepcopy(pair)
        before = copy.deepcopy(arguments)
        try:
            outcome = ("return", function(*arguments))
        except Exception as error:
            outcome = ("raise", type(error).__name__, str(error))
        assert arguments == before, "input mutation"
        outcomes.append(outcome)
    assert outcomes[0] == outcomes[1], (count, outcomes)
    count += 1
    exceptions += outcomes[0][0] == "raise"


def paths(value, prefix=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield prefix + (key,)
            yield from paths(child, prefix + (key,))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield prefix + (index,)
            yield from paths(child, prefix + (index,))


def change(pair, path, value, delete=False):
    parent = pair
    for key in path[:-1]:
        parent = parent[key]
    if delete:
        del parent[path[-1]]
    else:
        parent[path[-1]] = copy.deepcopy(value)


values = (None, True, False, -1, 0, 1, 2, 65535, 65536, "", "other", [], {}, [None])
for size in (1, 2, 3):
    for script in itertools.product(("S", "R", "D", "5"), repeat=size):
        for profile in ("stable-both", "hybrid-off", "hybrid-on"):
            compare(fixture(script, profile))

base = fixture()
all_paths = list(paths(list(base)))
for path in all_paths:
    for value in values:
        pair = list(copy.deepcopy(base))
        change(pair, path, value)
        compare(pair)
    pair = list(copy.deepcopy(base))
    change(pair, path, None, delete=True)
    compare(pair)

rng = random.Random(20261214)
for _ in range(3000):
    pair = list(copy.deepcopy(base))
    # Leaf replacements combine failures without invalidating later paths.
    leaves = [path for path in all_paths if not any(other[:len(path)] == path and len(other) > len(path) for other in all_paths)]
    for path in rng.sample(leaves, rng.randint(2, 8)):
        change(pair, path, rng.choice(values))
    compare(pair)
print(json.dumps(dict(cases=count, matching_exceptions=exceptions, mismatches=0, input_mutations=0)))
