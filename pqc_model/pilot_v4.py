"""Small Phase 4 extraction/linkage feasibility pilot, not the N=30 campaign."""

import argparse
import base64
import json
from pathlib import Path
from typing import Any, cast

from .capture_v4 import TraceSequenceRelay
from .compare_v4 import ablation_suite, classify, comparison_counts
from .evaluate_v3 import registry, source_fingerprints, write_json
from .observer_v4 import parse_connection
from .policy import canonical_hash
from .runtime_v3 import run_case

_Record = dict[str, Any]


def execute(registry_path: Path | str, output: Path | str) -> _Record:
    clients = registry(registry_path)
    by_name = {c["name"]: c for c in clients}
    by_name["curl-hrr-feasibility"] = dict(by_name["curl-default-retries"], groups=["C", "H"])
    selections: list[tuple[str, list[str]]] = [
        ("curl-default-retries", ["S"]),
        ("curl-retry-all-errors", ["R", "S"]),
        ("go-default", ["S"]),
        ("go-narrow", ["R", "S"]),
        ("java-default", ["S"]),
        ("java-narrow", ["R", "S"]),
        ("curl-hrr-feasibility", ["S"]),
    ]
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    manifest = dict(
        scope="seven-row feasibility pilot; not N=30",
        selections=[list(s) for s in selections],
        source_sha256=source_fingerprints(clients),
        selected_clients={name: by_name[name] for name, _ in selections},
        reference="project operation assessor; not independent ground truth",
        hypotheses="none tested as full preregistered Phase 4 claims",
    )
    write_json(output / "manifest.json", manifest)
    manifest_hash = canonical_hash(manifest)
    rows: list[_Record] = []
    for index, (name, script) in enumerate(selections):
        case = dict(
            case_id="pilot-" + name, script=script, cap_profile="stable-both", after_connections=1
        )
        allowed = (4588, 29) if name == "curl-hrr-feasibility" else (4588,)
        result = run_case(
            case,
            by_name[name],
            output / f"{index:02d}",
            relay_factory=TraceSequenceRelay,
            allowed_group_ids=allowed,
        )
        envelope = result["envelope"]
        parsed = []
        for observation in envelope["wire"]["observations"]:
            trace = observation["wire_trace"]
            extracted = cast(
                _Record,
                parse_connection(
                    base64.b64decode(trace["client_b64"], validate=True),
                    base64.b64decode(trace["server_b64"], validate=True),
                ),
            )
            extracted["connection_id"] = observation["connection_id"]
            if trace["errors"]:
                extracted["status"] = "unknown"
                extracted["errors"].extend(trace["errors"])
            parsed.append(extracted)
        row = dict(
            configuration=name,
            reference=result["verdict"],
            parsed=parsed,
            linked=classify(envelope, parsed, linkage=True),
            unlinked=classify(envelope, parsed, linkage=False),
            ablations=ablation_suite(envelope, parsed),
            evidence_path=f"{index:02d}/evidence.json",
        )
        rows.append(row)
        write_json(output / "results.json", rows)
    if source_fingerprints(clients) != manifest["source_sha256"]:
        raise ValueError("source or client changed during pilot")
    if canonical_hash(json.loads((output / "manifest.json").read_text())) != manifest_hash:
        raise ValueError("pilot manifest changed")
    reference = [r["reference"]["safety"] for r in rows]
    summary: _Record = dict(
        scope=manifest["scope"],
        rows=len(rows),
        manifest_sha256=manifest_hash,
        linked=comparison_counts(reference, [r["linked"]["safety"] for r in rows]),
        unlinked=comparison_counts(reference, [r["unlinked"]["safety"] for r in rows]),
    )
    summary["ablations"] = {
        name: comparison_counts(reference, [r["ablations"][name]["safety"] for r in rows])
        for name in rows[0]["ablations"]
    }
    write_json(output / "summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(execute(args.registry, args.output), indent=2))


if __name__ == "__main__":
    main()
