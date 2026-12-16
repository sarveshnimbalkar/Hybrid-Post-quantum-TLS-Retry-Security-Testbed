"""Independent synthetic refutation matrix for evaluator decomposition."""
import ast
import copy
import importlib.util
import json
import random
from pathlib import Path
from pqc_model import evaluate_v2 as current
from pqc_model.test_evaluator_characterization import comparison_cases, outcomes

root = Path(__file__).resolve().parents[3]
original_path = root / "docs/working-model-2026-12-14/evaluator/evaluate_v2-before.py"
spec = importlib.util.spec_from_file_location("pqc_model._independent_evaluator_before", original_path)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
assert outcomes(old.compare_execution) == outcomes(current.compare_execution)
old_ast = ast.parse(original_path.read_text())
new_ast = ast.parse((root / "pqc_model/evaluate_v2.py").read_text())
for name in ("select_rows", "evaluate", "main"):
    extract = lambda tree: ast.dump(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name))
    assert extract(old_ast) == extract(new_ast), name
count = 0
exceptions = 0

def compare(arguments):
    global count, exceptions
    results = []
    for fn in (old.compare_execution, current.compare_execution):
        args = copy.deepcopy(arguments)
        before = copy.deepcopy(args)
        try:
            result = ("return", fn(*args))
        except Exception as error:
            result = ("raise", type(error).__name__, str(error))
        assert args == before, "input mutation"
        results.append(result)
    assert results[0] == results[1], (count, results)
    count += 1
    exceptions += results[0][0] == "raise"

def paths(value, prefix=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield prefix + (key,)
            yield from paths(child, prefix + (key,))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield prefix + (index,)
            yield from paths(child, prefix + (index,))

def mutate(arguments, path, value, delete=False):
    parent = arguments
    for key in path[:-1]:
        parent = parent[key]
    if delete:
        del parent[path[-1]]
    else:
        parent[path[-1]] = copy.deepcopy(value)

values = (None, True, False, -1, 0, 1, 2, "", "H", "HR", "wrong", [], {}, [None])
cases = comparison_cases()
for case in cases.values():
    compare(case)
base = list(cases["valid"])
all_paths = [p for p in paths(base) if len(p) > 1]
for path in all_paths:
    for value in values:
        args = copy.deepcopy(base)
        mutate(args, path, value)
        compare(args)
    args = copy.deepcopy(base)
    mutate(args, path, None, delete=True)
    compare(args)
leaves = [p for p in all_paths if not any(q[:len(p)] == p and len(q) > len(p) for q in all_paths)]
rng = random.Random(2026121402)
for _ in range(6000):
    args = copy.deepcopy(base)
    for path in rng.sample(leaves, rng.randint(2, 10)):
        mutate(args, path, rng.choice(values))
    compare(args)
print(json.dumps(dict(cases=count, matching_exceptions=exceptions, mismatches=0, input_mutations=0, unchanged_other_functions=["select_rows", "evaluate", "main"])))
