"""Offline, source-bound phase 6 displays. No measurements are executed."""

import argparse
import csv
import hashlib
import json
import platform
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

_Record = dict[str, Any]

LABELS = ("PASS", "VIOLATION", "INCONCLUSIVE")


def sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def verify_hash(path: Path | str, expected: str) -> str:
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"hash mismatch: {path}")
    return actual


def verdict(value: object) -> str:
    if value not in LABELS:
        raise ValueError(f"missing or unsupported verdict: {value!r}")
    return value


def aggregate_cells(rows: Sequence[_Record]) -> list[_Record]:
    groups: defaultdict[tuple[Any, Any], list[_Record]] = defaultdict(list)
    seen = set()
    for row in rows:
        key = (row["case_id"], row["configuration"], row["repeat"])
        if key in seen:
            raise ValueError(f"duplicate trial: {key}")
        seen.add(key)
        verdict(row.get("observed", {}).get("safety"))
        if not isinstance(row.get("scenario_validation", {}).get("valid"), bool):
            raise ValueError("missing scenario validity")
        groups[key[:2]].append(row)
    result = []
    for (case, config), items in groups.items():
        counts = Counter(row["observed"]["safety"] for row in items)
        result.append(
            dict(
                case_id=case,
                configuration=config,
                n=len(items),
                **{key: counts[key] for key in LABELS},
                invalid_scenario=sum(not row["scenario_validation"]["valid"] for row in items),
            )
        )
    return result


def confusion(rows: Sequence[_Record], prediction: Callable[[_Record], object]) -> list[_Record]:
    counts = Counter(
        (verdict(row.get("observed", {}).get("safety")), verdict(prediction(row))) for row in rows
    )
    return [dict(reference=r, prediction=p, count=counts[r, p]) for r in LABELS for p in LABELS]


def write_csv(path: Path, rows: Sequence[_Record]) -> None:
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate(root: Path | str, out: Path | str, plots: bool = True) -> _Record:
    root = Path(root)
    out = Path(out)
    raw_path = root / "artifacts/phase4-n30/results.json"
    post_path = root / "artifacts/phase4-posthoc/n30-eligible-2026-12-07/results.json"
    check_path = root / "artifacts/phase4-n30/independent-integrity-check.json"
    check = json.loads(check_path.read_text())
    sources = {}
    for name in ("results", "summary", "manifest"):
        path = root / f"artifacts/phase4-n30/{name}.json"
        if name == "manifest":
            canonical = canonical_hash(json.loads(path.read_text()))
            if canonical != check["manifest_sha256"]:
                raise ValueError("canonical manifest hash mismatch")
            sources["manifest_canonical_sha256"] = canonical
            sources[str(path.relative_to(root))] = sha256(path)
        else:
            sources[str(path.relative_to(root))] = verify_hash(path, check[f"{name}_sha256"])
    for path in (post_path, check_path):
        sources[str(path.relative_to(root))] = sha256(path)
    rows = json.loads(raw_path.read_text())
    post = json.loads(post_path.read_text())
    if post["input_results_sha256"] != sha256(raw_path):
        raise ValueError("posthoc input mismatch")
    cells = aggregate_cells(rows)
    originals = [item["original"] for item in post["rows"]]
    if originals != rows:
        raise ValueError("posthoc original rows differ")
    if any(item.get("analysis_error") is not None for item in post["rows"]):
        raise ValueError("posthoc analysis error")
    tables = {
        name: confusion(
            rows,
            cast(Callable[[_Record], object], lambda row, n=name: row["ablations"][n]["safety"]),
        )
        for name in ("full_linkage", "without_linkage")
    }
    predictions = {
        (
            item["original"]["case_id"],
            item["original"]["configuration"],
            item["original"]["repeat"],
        ): item["posthoc"]["safety"]
        for item in post["rows"]
    }
    if len(predictions) != len(rows):
        raise ValueError("posthoc duplicate or missing rows")
    tables["posthoc_eligible"] = confusion(
        rows, lambda row: predictions[(row["case_id"], row["configuration"], row["repeat"])]
    )
    out.mkdir(parents=True, exist_ok=False)
    data = out / "data"
    figs = out / "figures"
    data.mkdir()
    figs.mkdir()
    write_csv(data / "configuration_counts.csv", cells)
    write_csv(
        data / "confusion_counts.csv",
        [dict(analysis=name, **item) for name, table in tables.items() for item in table],
    )
    cases = list(dict.fromkeys(x["case_id"] for x in cells))
    configs = list(dict.fromkeys(x["configuration"] for x in cells))
    mapping = {f"C{i + 1}": name for i, name in enumerate(configs)}
    provenance = {
        "schema": "phase6-figures/v1",
        "evidence_ids": ["E001", "E005"],
        "sources_sha256": sources,
        "hash_semantics": "sources path keys are raw file-byte SHA256; manifest_canonical_sha256 is parsed JSON sorted keys, compact separators, UTF-8 ensure_ascii=False, matching independent check",
        "code_path": "analysis/phase6/figure_data.py",
        "code_sha256": sha256(__file__),
        "python": platform.python_version(),
        "rows": len(rows),
        "cells": len(cells),
        "observed_counts": dict(Counter(x["observed"]["safety"] for x in rows)),
        "invalid_scenario_rows": sum(x["invalid_scenario"] for x in cells),
        "column_mapping": mapping,
        "semantics": {
            "reference": "project operation assessor; not independent ground truth",
            "posthoc": "original completed posthoc eligible-unlinked analysis; not preregistered",
            "population": "all saved completed rows; invalid scenarios retained and flagged; missing verdicts rejected",
            "uncertainty": "counts only; no CIs recomputed; repetitions are descriptive trials within this campaign",
        },
        "review": "automated counts and exports only; accountable human final-size scientific/accessibility review pending",
        "publisher": "unspecified; provisional general manuscript displays",
    }
    if plots:
        import matplotlib  # type: ignore[import-not-found]  # Optional plotting dependency; offline checks use plots=False.

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore[import-not-found]

        provenance["matplotlib"] = matplotlib.__version__
        with plt.rc_context(
            {
                "font.family": "DejaVu Sans",
                "font.size": 10,
                "svg.fonttype": "none",
                "figure.facecolor": "white",
            }
        ):
            fig, ax = plt.subplots(figsize=(13.8, 5.0), layout="constrained")
            lookup = {(x["case_id"], x["configuration"]): x for x in cells}
            values = [
                [
                    lookup[(case, config)]["VIOLATION"] / lookup[(case, config)]["n"]
                    if (case, config) in lookup
                    else float("nan")
                    for config in configs
                ]
                for case in cases
            ]
            im = ax.imshow(
                values, vmin=0, vmax=1, cmap="Blues", aspect="auto", interpolation="nearest"
            )
            for y, case in enumerate(cases):
                for x, config in enumerate(configs):
                    c = lookup.get((case, config))
                    label = (
                        "MISSING"
                        if c is None
                        else f"V{c['VIOLATION']} I{c['INCONCLUSIVE']}\nn={c['n']}"
                        + (f" !{c['invalid_scenario']}" if c["invalid_scenario"] else "")
                    )
                    ax.text(
                        x,
                        y,
                        label,
                        ha="center",
                        va="center",
                        fontsize=9,
                        color="white" if c and c["VIOLATION"] / c["n"] > 0.6 else "black",
                    )
            ax.set_xticks(range(len(configs)), list(mapping))
            ax.set_yticks(range(len(cases)), cases)
            ax.set_title("Observed verdicts by case and configuration (all saved trials)")
            ax.set_xlabel(
                "V: VIOLATION; I: INCONCLUSIVE; !: invalid scenario count. Zero V does not establish safety."
            )
            fig.colorbar(im, ax=ax, label="VIOLATION / actual n")
            export(fig, figs / "configuration_heatmap")
            plt.close(fig)
            fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.4), layout="constrained")
            titles = [
                "Frozen full linkage",
                "Frozen without linkage",
                "Posthoc eligible (not preregistered)",
            ]
            maximum = max(item["count"] for table in tables.values() for item in table)
            # Keep the descriptive table-name binding in this plotting-only iteration.
            for ax, (name, table), title in zip(axes, tables.items(), titles, strict=False):  # noqa: B007
                matrix = [
                    [
                        next(
                            t["count"]
                            for t in table
                            if t["reference"] == r and t["prediction"] == p
                        )
                        for p in LABELS
                    ]
                    for r in LABELS
                ]
                ax.imshow(matrix, vmin=0, vmax=maximum, cmap="Blues", interpolation="nearest")
                for y in range(3):
                    for x in range(3):
                        ax.text(
                            x,
                            y,
                            str(matrix[y][x]),
                            ha="center",
                            va="center",
                            color="white" if matrix[y][x] > maximum * 0.6 else "black",
                        )
                ax.set_xticks(range(3), ["P", "V", "I"])
                ax.set_yticks(
                    range(3), [f"{s} (n={sum(matrix[i])})" for i, s in enumerate(["P", "V", "I"])]
                )
                ax.set_xlabel("Analysis verdict")
                ax.set_ylabel("Project assessor reference")
                ax.set_title(title, fontsize=10)
            fig.suptitle(
                f"Count cross-tabs; each panel n={len(rows)}\nProject assessor reference is not independent ground truth",
                fontsize=12,
            )
            export(fig, figs / "assessor_confusion")
            plt.close(fig)
    (data / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    captions = f"""# Provisional manuscript display captions

## Figure 1: configuration heatmap
All {len(rows)} completed saved campaign rows, aggregated into {len(cells)} case/configuration cells; each annotation reports observed VIOLATION (V), INCONCLUSIVE (I), actual n, and invalid-scenario count (!) when nonzero. Color is V/n, with a fixed 0–1 scale; numbers supply redundant cues. PASS is n−V−I and is explicitly exported in `../data/configuration_counts.csv`. Invalid scenarios are retained, not silently excluded. Zero V does not establish safety; I indicates insufficient evidence. These are descriptive counts in one local campaign, not new measurements or independent replications. No confidence intervals are plotted. Evidence E001: `artifacts/phase4-n30/results.json`; source hashes, manifest/summary integrity bindings and transformation-code hash are in `../data/provenance.json`. Code: `analysis/phase6/figure_data.py`, `aggregate_cells` and `generate`. No image manipulation beyond plotting counts.

Configuration columns: {"; ".join(k + " = " + v for k, v in mapping.items())}.

Alt text: Six-by-eleven annotated heatmap of observed violation and inconclusive counts, with actual denominators and invalid scenario flags; exact PASS, VIOLATION, INCONCLUSIVE and invalid counts are in the accessible CSV.

## Figure 2: project assessor reference cross-tabs
Each panel includes all {len(rows)} saved rows and all nine pairs of P (PASS), V (VIOLATION), and I (INCONCLUSIVE), including the reference-I row. Rows are the project operation assessor's observed verdict; columns are the frozen full-linkage analysis, frozen without-linkage analysis, and the original posthoc eligible-unlinked analysis. The reference is not independent ground truth; these displays are agreement cross-tabs, not an accuracy validation. Posthoc is explicitly not preregistered. Invalid scenario rows are retained in every panel. Common color scale encodes raw pair counts; annotations state exact counts and row denominators. No uncertainty intervals, filtering, normalization, or inferential comparisons. E001 and E005: `artifacts/phase4-n30/results.json` and `artifacts/phase4-posthoc/n30-eligible-2026-12-07/results.json`. Exact pairs: `../data/confusion_counts.csv`. Source hashes and code binding: `../data/provenance.json`; code: `analysis/phase6/figure_data.py`, `confusion` and `generate`.

Alt text: Three annotated three-by-three count tables compare frozen and posthoc analyses against the project assessor, preserving inconclusive reference cases in each panel. Accessible CSV contains all 27 counts.

Both figures are provisional general manuscript exports; target venue requirements and accountable human final-size scientific/accessibility review remain pending. Created locally by Codex from existing artifacts; no external images reused.
"""
    (figs / "captions.md").write_text(captions, encoding="utf-8")
    return provenance


def export(fig: Any, stem: Path) -> None:
    fig.savefig(str(stem) + ".svg", facecolor="white", metadata={"Date": None})
    fig.savefig(str(stem) + ".png", dpi=180, facecolor="white")


def timeline_events(evidence: Mapping[str, Any]) -> list[_Record]:
    """Server fixture events only; no reconstructed wire/packet times."""
    events = evidence["server_capture"]["events"]
    accepts = [e for e in events if e["kind"] == "tcp_accept"]
    if not accepts:
        raise ValueError("timeline requires a saved tcp_accept")
    origin = accepts[0]["monotonic_ns"]
    previous_time = origin
    previous_seq = -1
    rows = []
    for event in events:
        stamp = event["monotonic_ns"]
        if stamp < previous_time or event["seq"] <= previous_seq:
            raise ValueError("nonmonotonic server event order")
        previous_time, previous_seq = stamp, event["seq"]
        rows.append(
            dict(
                seq=event["seq"],
                monotonic_ns=stamp,
                offset_ns=stamp - origin,
                offset_ms=(stamp - origin) / 1_000_000,
                connection_id=event["connection_id"],
                kind=event["kind"],
                details_json=json.dumps(event["details"], sort_keys=True),
            )
        )
    return rows


def load_bound_timeline_evidence(
    campaign: Path, row: Mapping[str, Any], expected_manifest_sha256: str
) -> tuple[Path, _Record]:
    """Validate the saved row-to-run binding before interpreting fixture events."""
    campaign = Path(campaign)
    manifest = json.loads((campaign / "manifest.json").read_text())
    manifest_sha256 = canonical_hash(manifest)
    if manifest_sha256 != expected_manifest_sha256:
        raise ValueError("canonical manifest hash mismatch")
    evidence_path = campaign / row["evidence_path"]
    binding_path = evidence_path.parent / "repeat-binding.json"
    binding_bytes = binding_path.read_bytes()
    if hashlib.sha256(binding_bytes).hexdigest() != row["binding_sha256"]:
        raise ValueError("saved execution binding hash mismatch")
    binding = json.loads(binding_bytes)
    task = {key: row[key] for key in ("case_id", "configuration", "repeat")}
    if binding["task"] != task:
        raise ValueError("saved execution binding task mismatch")
    if binding["manifest_sha256"] != manifest_sha256:
        raise ValueError("saved execution binding manifest hash mismatch")
    evidence_bytes = evidence_path.read_bytes()
    if hashlib.sha256(evidence_bytes).hexdigest() != binding["evidence_sha256"]:
        raise ValueError("saved evidence hash mismatch")
    return evidence_path, json.loads(evidence_bytes)


def generate_timeline(root: Path | str, out: Path | str, plots: bool = True) -> _Record:
    root, out = Path(root), Path(out)
    raw_path = root / "artifacts/phase4-n30/results.json"
    check_path = root / "artifacts/phase4-n30/independent-integrity-check.json"
    check = json.loads(check_path.read_text())
    verify_hash(raw_path, check["results_sha256"])
    row = next(
        r
        for r in json.loads(raw_path.read_text())
        if r["case_id"] == "reset"
        and r["configuration"] == "go-narrow"
        and r["scenario_validation"]["valid"]
        and r["observed"]["safety"] == "VIOLATION"
    )
    evidence_path, evidence = load_bound_timeline_evidence(
        raw_path.parent, row, check["manifest_sha256"]
    )
    events = timeline_events(evidence)
    connections = row["observed"]["connections"]
    wire = evidence["wire"]["observations"]
    if evidence["operation_id"] != row["observed"]["operation_id"]:
        raise ValueError("operation identity mismatch")
    by_wire = {w["connection_id"]: w for w in wire}
    connection_rows = []
    for connection in connections:
        w = by_wire[connection["wire_connection_id"]]
        if w["upstream_local_port"] != connection["peer_port"]:
            raise ValueError("wire identity/peer binding mismatch")
        if w["group_id"] != connection["group_id"]:
            raise ValueError("wire/assessor group mismatch")
        connection_rows.append(
            dict(
                connection_id=connection["connection_id"],
                wire_connection_id=w["connection_id"],
                peer_port=connection["peer_port"],
                group_id=connection["group_id"],
                group=w["group"],
                relay_boundary=w["wire_trace"]["boundary"],
                plaintext_bytes=connection["plaintext_bytes"],
                accepted_copies=connection["accepted_copies"],
                response_status=connection["response_status"],
                handshake_complete=connection["handshake_complete"],
                safety=connection["safety"],
            )
        )
    faults = [dict(w["fault"]) for w in wire if w.get("fault")]
    if not faults or any(
        not f["trigger_seen"] or not f["action_applied"] or f["error"] for f in faults
    ):
        raise ValueError("positive control requires applied valid fault")
    out.mkdir(parents=True, exist_ok=False)
    data, figs = out / "data", out / "figures"
    data.mkdir()
    figs.mkdir()
    write_csv(data / "seeded_timeline_events.csv", events)
    write_csv(data / "seeded_timeline_connections.csv", connection_rows)
    write_csv(data / "seeded_timeline_faults.csv", faults)
    provenance = dict(
        evidence_id="E001",
        selection="first valid original reset/go-narrow VIOLATION row in saved results order",
        repeat=row["repeat"],
        operation_id=evidence["operation_id"],
        source_path=evidence_path.relative_to(root).as_posix(),
        source_sha256=sha256(evidence_path),
        results_path=raw_path.relative_to(root).as_posix(),
        results_sha256=sha256(raw_path),
        binding_path=(evidence_path.parent / "repeat-binding.json").relative_to(root).as_posix(),
        binding_sha256=row["binding_sha256"],
        manifest_canonical_sha256=check["manifest_sha256"],
        code_path="analysis/phase6/figure_data.py",
        code_sha256=sha256(__file__),
        origin_monotonic_ns=events[0]["monotonic_ns"],
        time_scope="server_capture.events monotonic_ns; offset_ns = monotonic_ns minus first tcp_accept; offset_ms = offset_ns / 1000000; fault journal times are raw fixture monotonic_ns, not packet timestamps",
        scenario_validation=row["scenario_validation"],
        faults=faults,
        reset_outcomes=[w["reset_outcomes"] for w in wire if w.get("fault")],
        allowed_group_ids=evidence["allowed_group_ids"],
        connections=connection_rows,
        accepted_copies=row["observed"]["accepted_copies"],
        interpretation="seeded positive control in explicit application wrapper; not native automatic retry or a newly discovered attack",
        boundary="relay_received_before_fault_forwarding; relay ServerHello observation does not prove delivery to client",
        reviewer="agent preview inspection; accountable human review pending",
    )
    if plots:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        provenance["matplotlib"] = matplotlib.__version__
        with plt.rc_context(
            {"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"}
        ):
            fig, ax = plt.subplots(figsize=(12.8, 5.4), layout="constrained")
            labels = []
            for event in events:
                y = 9 - event["seq"]
                session = 1 if event["connection_id"] == events[0]["connection_id"] else 2
                ax.scatter(event["offset_ms"], y, color="#0072B2", marker="o", s=35)
                ax.annotate(
                    f"{event['offset_ms']:.4f} ms",
                    (event["offset_ms"], y),
                    xytext=(8, 0),
                    textcoords="offset points",
                    va="center",
                    fontsize=9,
                )
                labels.append(f"S{session} / {event['seq']}: {event['kind']}")
            for fault in faults:
                ms = (fault["monotonic_ns"] - events[0]["monotonic_ns"]) / 1_000_000
                ax.scatter(ms, 10, marker="x", color="black", s=80)
                ax.annotate(
                    f"{ms:.4f} ms",
                    (ms, 10),
                    xytext=(8, 0),
                    textcoords="offset points",
                    va="center",
                    fontsize=9,
                )
            ax.set_yticks(list(range(9, -1, -1)) + [10], labels + ["S1 / applied R fault journal"])
            ax.set_ylim(-0.6, 10.6)
            ax.set_xlim(-5, max(e["offset_ms"] for e in events) + 35)
            ax.set_xlabel("Saved server fixture monotonic offset from first TCP accept (ms)")
            ax.set_title(
                "Seeded positive control: reset / go-narrow / repeat 0\nExplicit wrapper; event sequence numbers identify exact saved records"
            )
            ax.grid(axis="x", alpha=0.2)
            export(fig, figs / "seeded_positive_control_timeline")
            plt.close(fig)
    (data / "seeded_timeline_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    caption = f"""# Seeded positive control timeline (E001)

The first valid reset/go-narrow VIOLATION trial in original results order (repeat {row["repeat"]}) is shown using only saved fixture events. Points are numbered server event sequence records; the cross is the applied R fault journal event, with zero trigger bytes forwarded. Session 1 failed its handshake and closed with zero plaintext bytes; session 2 selected X25519 (group 29), closed with 312 total plaintext bytes, accepted one payload copy (100-byte body), and recorded server response_written status 200. The explicit go-narrow application wrapper switched configured groups H to C; this is a seeded positive control, not a native automatic retry finding or new attack.

The horizontal coordinate is server_capture.events.monotonic_ns minus the first tcp_accept (raw origin {events[0]["monotonic_ns"]} ns), divided by 1,000,000 for milliseconds. These are local monotonic fixture event offsets, not packet timestamps, synchronized network latency, or client wall-clock measurements. Closely spaced records retain exact separate seq/raw-ns values in the CSV. Fault journal time uses the same saved fixture monotonic time domain. Relay wire records have boundary relay_received_before_fault_forwarding: observing a ServerHello there does not establish its receipt by the client. Session 1 has no selected group; group 4588 appears only in its offered ClientHello.

Source: `{evidence_path.relative_to(root).as_posix()}`, SHA-256 `{sha256(evidence_path)}`. Code: `analysis/phase6/figure_data.py`, timeline_events and generate_timeline. Data: `../data/seeded_timeline_events.csv`, `../data/seeded_timeline_connections.csv`, `../data/seeded_timeline_faults.csv`; exact source/code hashes, validity and reset outcomes: `../data/seeded_timeline_provenance.json`. All events retained; no synthetic timestamps, exclusions, or uncertainty estimates. No new experiment was run. General provisional manuscript export; accountable human final-size review pending.

Alt text: Two server sessions in a seeded wrapper trial. First TCP accept is time zero, an applied reset is followed by handshake failure and zero plaintext; the second session accepts a classical X25519 connection and a payload, then records HTTP 200. Numbered events map to raw timestamp CSV records.
"""
    (figs / "seeded_timeline_caption.md").write_text(caption)
    (out / "case-study.md").write_text(
        caption.replace(
            "# Seeded positive control timeline (E001)",
            "# Case study: seeded reset positive control",
        )
    )
    return provenance


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument(
        "--output", type=Path, required=True, help="new directory; refuses overwrite"
    )
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument("--timeline-only", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            (generate_timeline if args.timeline_only else generate)(
                args.root, args.output, not args.no_plots
            ),
            indent=2,
        )
    )
