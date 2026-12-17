"""Offline check of saved study bindings, original assessments and public hashes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def verify(root):
    from pqc_model.evaluate_v3 import write_json
    from pqc_model.evidence_v3 import assess
    from pqc_model.execution_v3 import validate_execution
    from scripts.check_golden import artifacts, contained, digest, equal, read_json
    from scripts.compatibility_report import load_inputs, summarize
    from scripts.compatibility_study import case_for, client_for
    from scripts.diagnose_java import invocation_summary

    manifest, rows, hashes = load_inputs(root)
    summary = summarize(manifest, rows)
    if (
        not summary["population_complete"]
        or summary["measurement_issues"]
        or summary["outcome_deviations"]
    ):
        raise ValueError("study is incomplete or has declared deviations")
    acquisition = root / "acquisition"
    cells = {cell["cell_id"]: cell for cell in manifest["cells"]}
    inputs, outputs = [], []
    public_hashes = tls_rows = control_rows = 0
    for task, row in zip(manifest["tasks"], rows, strict=True):
        for key in ("cell_id", "repeat", "pair_id", "mode"):
            equal(task[key], row[key], "task order/identity " + key)
        path = contained(acquisition, row["evidence_path"])
        observed = read_json(path)
        raw = read_json(path.parent / "client.raw.json")
        equal(invocation_summary(raw), row["invocation"], "raw invocation summary")
        cell = cells[row["cell_id"]]
        client = client_for(cell, row["mode"], Path(manifest["classes"]))
        equal(
            raw["command"][: len(client["command"])], client["command"], "runtime command binding"
        )
        for flag, value in (
            ("--operation", task["operation"]["operation_id"]),
            ("--groups", ",".join(cell["groups"])),
            ("--profile", "retry"),
        ):
            equal(raw["command"][raw["command"].index(flag) + 1], value, flag)
        if "guard_control" in row:
            equal(observed, row["guard_control"], "saved listener control")
            if "verdict" in row or not (
                observed["started_ns"]
                <= raw["started_ns"]
                <= raw["finished_ns"]
                <= observed["finished_ns"]
            ):
                raise ValueError("invalid preconnection control or fabricated TLS verdict")
            control_rows += 1
        else:
            equal(assess(observed), row["verdict"], "reassessed original verdict")
            equal(
                validate_execution(observed, case_for(cell)),
                row["scenario_validation"],
                "reassessed scenario",
            )
            equal(
                read_json(path.parent / "case.json"),
                dict(case=case_for(cell), client=client),
                "saved case and client",
            )
            equal(observed["operation_id"], task["operation"]["operation_id"], "original operation")
            equal(
                observed["payload_sha256"],
                hashlib.sha256(task["operation"]["payload"].encode()).hexdigest(),
                "original payload",
            )
            equal(
                observed["allowed_group_ids"],
                [{"H": 4588, "C": 29}[g] for g in cell["original_groups"]],
                "original policy",
            )
            public_hashes += artifacts(path.parent)
            tls_rows += 1
        inputs.append(hashlib.sha256(path.read_bytes()).hexdigest())
        outputs.append(row)
    return dict(
        rows=len(rows),
        tls_reassessed=tls_rows,
        listener_controls=control_rows,
        public_artifact_hashes_checked=public_hashes,
        listener_record_bindings_checked=control_rows,
        client_invocation_summaries_checked=len(rows),
        evidence_sha256=digest(inputs),
        outputs_sha256=digest(outputs),
        **hashes,
    ), write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    result, write_json = verify(args.study.resolve())
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "verification.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
