"""Regenerate only the measured technical tables from saved, hash-bound inputs."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BEGIN = "<!-- BEGIN VERIFIED RESULTS -->"
END = "<!-- END VERIFIED RESULTS -->"


def tables(root):
    from scripts.compatibility_report import load_inputs, summarize

    manifest, rows, _ = load_inputs(root / "artifacts/compatibility-2026-12-17/formal-n30")
    summary = summarize(manifest, rows)
    if (
        not summary["population_complete"]
        or summary["measurement_issues"]
        or summary["outcome_deviations"]
    ):
        raise ValueError("incomplete or deviating acquisition; do not generate a passing report")
    lines = [
        f"Formal acquisition: **{summary['recorded_rows']}/{summary['declared_rows']} invocations**, all declared pairs retained; source/runtime unchanged.",
        "",
        "| Condition | Baseline completed | Guarded completed | Guard refusals / observed decisions | Descriptive refusal Wilson 95% | Complete zero-connect refusals |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for cell in summary["cells"]:
        baseline = cell["baseline"]["completion"].get("completed", 0)
        guarded = (
            cell["guarded"]["completion"].get("completed", 0)
            if cell["authorized"]
            else "Not a TLS acquisition"
        )
        interval = "–".join(f"{value * 100:.2f}%" for value in cell["guard_refusal_wilson95"])
        lines.append(
            f"| {cell['cell_id']} | {baseline} | {guarded} | {cell['guard_refusals']}/{cell['refusal_observed_trials']} | {interval} | {cell['guarded_zero_connection_refusals']} |"
        )
    lines += [
        "",
        "Paired guard-entrypoint minus baseline process time, including JVM startup:",
        "",
        "| Authorized condition | Complete valid pairs | Mean difference (ms) | Bootstrap 95% interval (ms) |",
        "| --- | --- | --- | --- |",
    ]
    for cell in summary["cells"]:
        if not cell["authorized"]:
            continue
        timing = cell["latency"]
        interval = ", ".join(f"{value * 1000:.3f}" for value in timing["bootstrap95_seconds"])
        lines.append(
            f"| {cell['cell_id']} | {timing['n']} | {timing['mean_seconds'] * 1000:.3f} | [{interval}] |"
        )
    lines += [
        "",
        "Every timing interval crosses zero. This experiment does not resolve a measurable guard-wrapper overhead or establish zero cost. Negative means do not establish speedups.",
        "No authorized refusal was observed; per-cell uncertainty remains wide. These fixture-specific shared-host observations do not establish a production false-block rate.",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from scripts.reproduce_results import emit

    target = Path(__file__).with_name("README.md")
    current = target.read_text(encoding="utf-8")
    before, remainder = current.split(BEGIN, 1)
    _, after = remainder.split(END, 1)
    output = before + BEGIN + "\n" + tables(ROOT) + "\n" + END + after
    accepted = emit(output, target, write=args.write)
    print({"matches": accepted, "written": args.write})
    return int(not accepted)


if __name__ == "__main__":
    raise SystemExit(main())
