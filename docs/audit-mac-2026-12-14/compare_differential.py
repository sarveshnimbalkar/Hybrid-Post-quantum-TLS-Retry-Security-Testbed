"""Reproducible differential characterization; not an independent correctness oracle."""

import argparse
import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pqc_model.test_evidence_v3 import envelope


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paths(value, prefix=()):
    result = [prefix]
    children = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else []
    for key, child in children:
        result.extend(paths(child, prefix + (key,)))
    return result


def outcome(module, e, p, linkage):
    original = copy.deepcopy((e, p))
    try:
        result = ("result", module.classify(e, p, linkage=linkage))
    except Exception as exc:
        result = ("exception", type(exc).__name__, str(exc))
    if (e, p) != original:
        raise AssertionError("classifier mutated its input")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    before, after = load("before", args.before), load("after", args.after)
    rng = random.Random(20261214)
    values = [None, True, False, -1, 0, 1, 29, 4588, 65536, 40000.0, "", "unknown", [], {}, [1]]
    counts = {"comparisons": 0, "differences": 0, "ablation_comparisons": 0}
    for groups in [(4588,), (29,), (4588, 29), (29, 4588)]:
        base = envelope(groups)
        parsed = [dict(connection_id=i + 1, status="observed", selected_group=g, errors=[]) for i, g in enumerate(groups)]
        if before.ablation_suite(base, parsed) != after.ablation_suite(base, parsed):
            raise AssertionError("ablation outputs differ")
        counts["ablation_comparisons"] += 1
        for trial in range(2000):
            record = copy.deepcopy([base, parsed])
            for _ in range(rng.randrange(1, 5)):
                path = rng.choice(paths(record)[1:])
                parent = record
                for key in path[:-1]:
                    parent = parent[key]
                key = path[-1]
                if rng.randrange(4) == 0 and isinstance(parent, dict):
                    del parent[key]
                else:
                    parent[key] = copy.deepcopy(rng.choice(values))
            e, p = record
            for linkage in (False, True):
                a, b = outcome(before, e, p, linkage), outcome(after, e, p, linkage)
                counts["comparisons"] += 1
                if a != b:
                    counts["differences"] += 1
                    print(json.dumps(dict(groups=groups, trial=trial, linkage=linkage, input=record, before=a, after=b)))
                    return 1
    print(json.dumps(dict(seed=20261214, **counts), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
