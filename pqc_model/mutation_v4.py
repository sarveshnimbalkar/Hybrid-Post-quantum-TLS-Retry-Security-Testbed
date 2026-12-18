"""Run three real classifier code mutants in disposable offline copies."""

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, cast

OPERATORS = ("flip_membership", "ignore_plaintext", "weaken_pass")
TEST_MODULES = ("pqc_model.test_evidence_v3",)


def mutate_source(source: str, operator: str) -> str:
    """Change exactly one known AST gate, rejecting unexpected classifier drift."""
    if operator not in OPERATORS:
        raise ValueError("unknown operator")
    tree = ast.parse(source)
    changed = 0
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.IfExp)
            and isinstance(node.body, ast.Constant)
            and node.body.value == "VIOLATION"
        ):
            gate = node.test
            if (
                not isinstance(gate, ast.BoolOp)
                or ast.unparse(gate) != "group_known and positive and (group not in policy)"
            ):
                raise ValueError("unexpected violation gate")
            if operator == "flip_membership":
                cast(ast.Compare, gate.values[-1]).ops = [ast.In()]
                changed += 1
            elif operator == "ignore_plaintext":
                gate.values.pop(1)
                changed += 1
        if (
            operator == "weaken_pass"
            and isinstance(node, ast.If)
            and ast.unparse(node.test)
            == "conns and (not reasons) and all((c['safety'] == 'PASS' for c in conns))"
        ):
            node.test = ast.parse(
                "conns and all(c['group_id'] is not None for c in conns)", mode="eval"
            ).body
            changed += 1
    if changed != 1:
        raise ValueError(f"expected one mutation, found {changed}")
    ast.fix_missing_locations(tree)
    return ast.unparse(tree) + "\n"


def _execute(root: Path, timeout: float) -> dict[str, Any]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable,
        "-I",
        "-c",
        'import sys,unittest;sys.path.insert(0,".");s=unittest.defaultTestLoader.loadTestsFromNames('
        + repr(list(TEST_MODULES))
        + ");r=unittest.TextTestRunner(verbosity=2).run(s);sys.exit(0 if r.wasSuccessful() and r.testsRun and not r.skipped else 1)",
    ]
    try:
        # Run this interpreter on fixed test modules with arguments and no shell.
        run = subprocess.run(  # noqa: S603
            command, cwd=root, env=env, text=True, capture_output=True, timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        return dict(
            status="timeout",
            returncode=None,
            stdout=str(exc.stdout or ""),
            stderr=str(exc.stderr or ""),
        )
    log = run.stdout + "\n" + run.stderr
    ran = re.search(r"Ran (\d+) tests?", log)
    if (
        not ran
        or int(ran.group(1)) < 1
        or re.search(r"errors=[1-9]|skipped=[1-9]|Traceback.*ImportError", log)
    ):
        status = "invalid"
    elif run.returncode == 0 and re.search(r"\bOK\b", log):
        status = "survived"
    elif run.returncode == 1 and re.search(r"failures=[1-9]", log):
        status = "killed"
    else:
        status = "invalid"
    return dict(status=status, returncode=run.returncode, stdout=run.stdout, stderr=run.stderr)


def run_mutations(
    repository: Path | str, output: Path | str, timeout: float = 20
) -> dict[str, Any]:
    """Baseline must pass. Mutants touch only copied classifier code, never fixtures."""
    if not 0 < timeout <= 30:
        raise ValueError("timeout must be positive and at most 30 seconds")
    repository = Path(repository).resolve()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = dict(
        schema="code-mutation/v4", test_modules=list(TEST_MODULES), mutants=[]
    )
    source = (repository / "pqc_model/evidence_v3.py").read_text(encoding="utf-8")
    report["source_sha256"] = hashlib.sha256(source.encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="pqc-phase4-mutants-") as temporary:
        root = Path(temporary)
        for folder in ("pqc_model", "scripts"):
            shutil.copytree(
                repository / folder,
                root / folder,
                # Generated runs contain disposable keys, not mutation-test inputs.
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "runs"),
            )
        baseline = _execute(root, timeout)
        report["baseline"] = baseline
        if baseline["status"] == "survived":
            for operator in OPERATORS:
                try:
                    changed = mutate_source(source, operator)
                    compile(changed, "evidence_v3.py", "exec")
                    (root / "pqc_model/evidence_v3.py").write_text(changed, encoding="utf-8")
                    (output / (operator + ".py")).write_text(changed, encoding="utf-8")
                    result = _execute(root, timeout)
                except (ValueError, SyntaxError) as exc:
                    result = dict(status="invalid", error=str(exc))
                report["mutants"].append(dict(operator=operator, **result))
    report["counts"] = {
        s: sum(r["status"] == s for r in report["mutants"])
        for s in ("killed", "survived", "invalid", "timeout")
    }
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_mutations(Path(__file__).resolve().parents[1], args.output)
    print(json.dumps(report["counts"], indent=2))
    return int(
        report["baseline"]["status"] != "survived"
        or len(report["mutants"]) != 3
        or report["counts"]["killed"] != 3
    )


if __name__ == "__main__":
    raise SystemExit(main())
