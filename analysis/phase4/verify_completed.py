"""Read-only verification of the named completed campaign; no acquisitions."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pqc_model.policy import canonical_hash
from pqc_model.repeat_v4 import (
    _recover_rows,
    dependency_fingerprints,
    fixture_fingerprints,
    source_fingerprints,
    summarize,
)


def main() -> None:
    if not __debug__:
        raise RuntimeError(
            "Completed-campaign verification requires assertions; run without -O or -OO."
        )
    root = Path("artifacts/phase4-n30").resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    # The entry guard rejects optimized Python before these verification assertions.
    assert source_fingerprints(manifest["clients"]) == manifest["source_sha256"]  # noqa: S101
    # The entry guard rejects optimized Python before these verification assertions.
    assert dependency_fingerprints() == manifest["scapy_sha256"]  # noqa: S101
    # The entry guard rejects optimized Python before these verification assertions.
    assert fixture_fingerprints() == manifest["fixture_sha256"]  # noqa: S101
    # The entry guard rejects optimized Python before these verification assertions.
    assert json.loads(Path("pqc_model/testdata/v4/prereg-n30.json").read_text()) == manifest  # noqa: S101
    print("Source, runtime, dependency and manifest pins verified.", flush=True)
    # The population is already complete. Reject incompleteness before invoking
    # recovery, whose interruption path would otherwise persist unknown rows.
    # The entry guard rejects optimized Python before these verification assertions.
    assert len(list((root / "rows").glob("*.json"))) == len(manifest["tasks"]) == 1980  # noqa: S101
    saved = _recover_rows(root, manifest["tasks"], manifest)
    rows = json.loads((root / "results.json").read_text())
    # The entry guard rejects optimized Python before these verification assertions.
    assert rows == [saved[i] for i in sorted(saved)]  # noqa: S101
    print("All saved evidence bindings and result rows verified.", flush=True)
    summary = json.loads((root / "summary.json").read_text())
    # JSON object keys are strings, including integer outcome categories.
    # Normalize the recomputation through its actual serialization contract.
    recomputed = json.loads(json.dumps(summarize(rows, manifest["repeats"])))
    # The entry guard rejects optimized Python before these verification assertions.
    assert all(summary[k] == value for k, value in recomputed.items())  # noqa: S101
    # The entry guard rejects optimized Python before these verification assertions.
    assert summary["manifest_sha256"] == canonical_hash(manifest)  # noqa: S101
    tag = summary["preregistration_tag"]
    # The entry guard rejects optimized Python before these verification assertions.
    assert (  # noqa: S101
        # Run local Git for repository binding checks with arguments and no shell. Git is an intentional PATH dependency; arguments run without a shell.
        subprocess.check_output(["git", "cat-file", "-t", "refs/tags/" + tag], text=True).strip()  # noqa: S603, S607
        == "tag"
    )
    # The entry guard rejects optimized Python before these verification assertions.
    assert (  # noqa: S101
        # Run local Git for repository binding checks with arguments and no shell. Git is an intentional PATH dependency; arguments run without a shell.
        subprocess.check_output(["git", "rev-parse", tag + "^{commit}"], text=True).strip()  # noqa: S603, S607
        == summary["preregistration_commit"]
    )
    # The entry guard rejects optimized Python before these verification assertions.
    assert (  # noqa: S101
        json.loads(
            # Run local Git for repository binding checks with arguments and no shell. Git is an intentional PATH dependency; arguments run without a shell.
            subprocess.check_output(["git", "show", tag + ":pqc_model/testdata/v4/prereg-n30.json"])  # noqa: S603, S607
        )
        == manifest
    )
    # The entry guard rejects optimized Python before these verification assertions.
    assert len({(r["case_id"], r["configuration"]) for r in rows}) == 66  # noqa: S101
    # The entry guard rejects optimized Python before these verification assertions.
    assert all(s["attempted"] == 30 and s["statistics"]["n"] == 30 for s in summary["series"])  # noqa: S101
    report = dict(
        verified=True,
        rows=len(rows),
        cells=66,
        attempts_per_cell=30,
        verdicts_per_cell=30,
        manifest_sha256=canonical_hash(manifest),
        results_sha256=hashlib.sha256((root / "results.json").read_bytes()).hexdigest(),
        summary_sha256=hashlib.sha256((root / "summary.json").read_bytes()).hexdigest(),
        checks=[
            "source/runtime/dependency pins",
            "all saved evidence artifact and execution bindings",
            "saved rows equal results",
            "JSON-normalized exact summary recomputation",
            "annotated tag manifest binding",
            "unique complete task population",
        ],
    )
    (root / "independent-integrity-check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
