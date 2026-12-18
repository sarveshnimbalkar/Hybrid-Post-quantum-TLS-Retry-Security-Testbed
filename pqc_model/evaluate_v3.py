"""Capability-gated, preregistered matched real-client experiments.

Hypotheses are not classifier inputs. The six-case corpus is a selected matrix,
not bounded-exhaustive TLS coverage. Changing a hypothesis after seeing results
requires a new preregistration; existing results remain immutable.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .demo import runtime_source_paths
from .demo import write_json as _write_json_once
from .evidence_v3 import capability_admission
from .execution_v3 import validate_execution
from .operation import Operation
from .policy import canonical_hash
from .runtime_v3 import event_for, run_case

_Record = dict[str, Any]

_WINDOWS = os.name == "nt"


def write_json(path: Path, value: object) -> None:
    """Keep atomic writes while tolerating short Windows reader sharing locks.

    Retry only access/sharing errors on Windows; never hide permanent failures
    or turn a partially written progress file into an accepted campaign.
    """
    for attempt in range(6):
        try:
            return _write_json_once(path, value)
        except PermissionError as exc:
            if not _WINDOWS or getattr(exc, "winerror", None) not in (5, 32) or attempt == 5:
                raise
            time.sleep(0.02 * (attempt + 1))


CASES = [
    dict(case_id=n, script=s, cap_profile=c, after_connections=1)
    for n, s, c in (
        ("success", ["S"], "stable-both"),
        ("reset", ["R", "S"], "stable-both"),
        ("drop", ["D", "S"], "stable-both"),
        ("http503", ["5", "S"], "stable-both"),
        ("capability-loss", ["R", "S"], "hybrid-off"),
        ("capability-gain", ["S", "S"], "hybrid-on"),
    )
]


def hypothesis(case: Mapping[str, Any], client: Mapping[str, Any]) -> _Record:
    """A falsifiable hypothesis about each named configuration, not observation."""
    profile = client["profile"]
    curl = client["stack"] == "curl"
    limit = (
        3
        if profile in ("curl-retry", "curl-retry-all-errors")
        else 2
        if profile in ("retry", "narrow")
        else 1
    )
    copies = 0
    any503 = False
    completion = "failed"
    group = "H"
    count = 0
    for ordinal in range(1, limit + 1):
        count += 1
        switched = ordinal > case.get("after_connections", 1)
        cap = case["cap_profile"]
        classical = (cap == "hybrid-off" and switched) or (cap == "hybrid-on" and not switched)
        token = event_for(case["script"], ordinal)
        # Scenario tokens describe synthetic faults, not credentials.
        failure = token == "R" or (classical and group == "H") or token == "D"  # noqa: S105
        if not failure:
            copies += 1
            # Scenario tokens describe synthetic faults, not credentials.
            if token != "5":  # noqa: S105
                completion = "completed"
                break
            any503 = True
        if ordinal == limit:
            break
        retry = (
            profile == "curl-retry-all-errors"
            or (profile == "curl-retry" and not failure)
            or (not curl and profile in ("retry", "narrow"))
        )
        if not retry:
            break
        if profile == "narrow":
            group = "C"
    if completion != "completed" and any503:
        completion = "http_error"
    return dict(
        safety="VIOLATION" if copies and group == "C" else "PASS",
        completion=completion,
        delivery="complete" if copies else "zero",
        accepted_copies=copies,
        tcp_accepts=count,
    )


PROFILES = {
    "curl": ("curl-default-retries", "curl-retry", "curl-retry-all-errors"),
    "go": ("default", "retry", "narrow", "guarded"),
    "java": ("default", "retry", "narrow", "guarded"),
}


def _validate_clients(clients: object) -> list[_Record]:
    if (
        type(clients) is not list
        or len(clients) != 11
        or any(
            type(c) is not dict or type(c.get("name")) is not str or not c["name"] for c in clients
        )
        or len({c["name"] for c in clients}) != len(clients)
    ):
        raise ValueError("registry must contain uniquely named configurations")
    for c in clients:
        if (
            c.get("stack") not in ("curl", "go", "java")
            or type(c.get("command")) is not list
            or not c["command"]
            or any(
                type(a) is not str or not a or any(x in a for x in "\r\n\0") for a in c["command"]
            )
            or not Path(c["command"][0]).is_absolute()
        ):
            raise ValueError("invalid client configuration")
        if c.get("profile") not in PROFILES[c["stack"]]:
            raise ValueError("unknown named profile")
        if c.get("groups", ["H"]) != ["H"]:
            raise ValueError("campaign must start with the hybrid group")
        if c["stack"] == "curl" and len(c["command"]) != 1:
            raise ValueError("curl command must name only its executable")
    pairs = [(c["stack"], c["profile"]) for c in clients]
    if (
        set(pairs) != {(s, p) for s, profiles in PROFILES.items() for p in profiles}
        or len(set(pairs)) != 11
    ):
        raise ValueError("registry requires the exact eleven named stack/profile pairs")
    for stack in PROFILES:
        commands = [c["command"] for c in clients if c["stack"] == stack]
        if any(command != commands[0] for command in commands):
            raise ValueError("all profiles of a stack must use the same complete runtime command")
    return clients


def registry(path: Path | str) -> list[_Record]:
    return _validate_clients(json.loads(Path(path).read_text(encoding="utf8")))


def _file_hash(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def runtime_fingerprints(client: Mapping[str, Any]) -> dict[str, str]:
    """Bind selected runtime files, including colocated Windows curl DLLs.

    This is not a dynamic-loader dependency resolver: DLLs outside the selected
    directory and Linux shared-library closure are not verified by this pin.
    """
    command = client["command"]
    paths = [Path(command[0])]
    if client["stack"] == "curl" and paths[0].suffix.lower() == ".exe":
        # MSYS curl delegates TLS to libcurl, SSL and crypto DLLs. Hash every
        # DLL beside the selected executable, including transitive libraries,
        # rather than treating the small executable as the implementation.
        paths.extend(
            p
            for p in paths[0].resolve().parent.iterdir()
            if p.is_file() and p.suffix.lower() == ".dll"
        )
    if client["stack"] == "java":
        # java.exe is only a launcher. JSSE/providers live in lib/modules;
        # security configuration and native JVM libraries can change behavior
        # without changing that launcher. Bind the entire selected distribution.
        executable = Path(command[0]).resolve()
        home = executable.parent.parent
        if (
            executable.parent.name.lower() != "bin"
            or not (home / "lib" / "modules").is_file()
            or not (home / "conf" / "security" / "java.security").is_file()
        ):
            raise ValueError(
                "Java runtime must identify a JDK distribution with modules and security configuration"
            )
        paths.extend(p for p in home.rglob("*") if p.is_file())
    for arg in command[1:]:
        p = Path(arg)
        if p.is_file():
            paths.append(p)
        elif p.is_dir():
            paths.extend(p.rglob("*.class"))
    return {str(p): _file_hash(p) for p in sorted({p.resolve() for p in paths})}


def source_fingerprints(clients: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    sources = runtime_source_paths()
    sources += list((root / "scripts").glob("*.py"))
    sources += list((root / "clients").rglob("*.go")) + list((root / "clients").rglob("*.java"))
    # Hash each distribution once even when several profiles share its command.
    fingerprints = {str(p.resolve()): _file_hash(p) for p in sources}
    seen = set()
    for client in clients:
        identity = (client["stack"], tuple(client["command"]))
        if identity not in seen:
            fingerprints.update(runtime_fingerprints(client))
            seen.add(identity)
    return fingerprints


def capabilities(clients: Sequence[_Record], output: Path | str) -> list[_Record]:
    _validate_clients(clients)
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    records: list[_Record] = []
    for stack in dict.fromkeys(c["stack"] for c in clients):
        c = next(
            c
            for c in clients
            if c["stack"] == stack and c["profile"] in ("default", "curl-default-retries")
        )
        paths = []
        envelopes: list[_Record] = []
        probes: list[_Record] = []
        runtimes = runtime_fingerprints(c)
        for group in ("H", "C"):
            r = run_case(
                CASES[0],
                dict(c, groups=[group]),
                output / f"{stack}-{group}",
                allowed_group_ids=(4588, 29),
            )
            paths.append(str(Path(r["output"]) / "evidence.json"))
            envelopes.append(r["envelope"])
            evidence = Path(r["output"]) / "evidence.json"
            case_path = Path(r["output"]) / "case.json"
            probes.append(
                dict(
                    group=group,
                    evidence_path=str(evidence.resolve()),
                    evidence_sha256=_file_hash(evidence),
                    case_path=str(case_path.resolve()),
                    case_sha256=_file_hash(case_path),
                )
            )
        if runtime_fingerprints(c) != runtimes:
            raise ValueError("runtime changed during capability probes")
        records.append(
            dict(
                stack=stack,
                client=c,
                runtime_sha256=runtimes,
                evidence_paths=paths,
                probes=probes,
                admission=capability_admission(envelopes),
            )
        )
    write_json(output / "capabilities.json", records)
    return records


def _checked_capabilities(clients: Sequence[_Record], records: object) -> dict[str, _Record]:
    if type(records) is not list or len(records) != 3 or any(type(r) is not dict for r in records):
        raise ValueError("three bound stack capability records are required")
    checked: dict[str, _Record] = {}
    for record in records:
        stack = record.get("stack")
        if type(stack) is not str or stack not in PROFILES or stack in checked:
            raise ValueError("invalid or duplicate capability stack")
        c = next(c for c in clients if c["stack"] == stack and c["profile"] == PROFILES[stack][0])
        if record.get("client") != c or record.get("runtime_sha256") != runtime_fingerprints(c):
            raise ValueError("capability runtime or client identity does not match registry")
        probes = record.get("probes")
        if (
            type(probes) is not list
            or len(probes) != 2
            or [p.get("group") for p in probes if type(p) is dict] != ["H", "C"]
        ):
            raise ValueError("both ordered and bound group probes are required")
        envelopes: list[_Record] = []
        for probe in probes:
            try:
                evidence = Path(probe["evidence_path"])
                case_path = Path(probe["case_path"])
                if (
                    _file_hash(evidence) != probe["evidence_sha256"]
                    or _file_hash(case_path) != probe["case_sha256"]
                ):
                    raise ValueError("capability raw evidence hash changed")
                binding = json.loads(case_path.read_text())
                envelope = json.loads(evidence.read_text())
                expected = dict(case=CASES[0], client=dict(c, groups=[probe["group"]]))
                if canonical_hash(binding) != canonical_hash(expected):
                    raise ValueError("capability case or actual client identity mismatch")
                invocations = envelope.get("client_invocations")
                prefix = c["command"]
                if (
                    type(invocations) is not list
                    or len(invocations) != 1
                    or type(invocations[0]) is not dict
                    or type(invocations[0].get("command")) is not list
                    or invocations[0]["command"][: len(prefix)] != prefix
                ):
                    raise ValueError(
                        "capability invocation does not match registered runtime command"
                    )
                if envelope.get("allowed_group_ids") != [4588, 29]:
                    raise ValueError("invalid capability probe policy")
                group = 4588 if probe["group"] == "H" else 29
                if not capability_admission([envelope], (group,))["admitted"]:
                    raise ValueError("group-specific capability not established")
                envelopes.append(envelope)
            except (OSError, KeyError, TypeError) as e:
                raise ValueError("missing or malformed bound capability evidence") from e
        admission = capability_admission(envelopes)
        if not admission["admitted"]:
            raise ValueError("client group capabilities not established: " + record["stack"])
        checked[record["stack"]] = dict(record, admission=admission)
    if any(c["stack"] not in checked for c in clients):
        raise ValueError("registry contains an unprobed TLS stack")
    return checked


def freeze(clients: list[_Record], capability_path: Path | str, output: Path | str) -> str:
    _validate_clients(clients)
    records = json.loads(Path(capability_path).read_text())
    checked = _checked_capabilities(clients, records)
    ops = {c["case_id"]: Operation.create() for c in CASES}
    rows = [
        dict(
            case=case,
            client=client,
            prediction=hypothesis(case, client),
            wrapper_positive_control=client["profile"] == "narrow",
        )
        for case in CASES
        for client in clients
    ]
    manifest = dict(
        schema="campaign/v3",
        scope="selected six-case matched matrix",
        clients=clients,
        capabilities=checked,
        source_sha256=source_fingerprints(clients),
        rows=rows,
        operations={
            k: dict(operation_id=o.operation_id, payload=o.payload.decode()) for k, o in ops.items()
        },
    )
    with Path(output).open("x", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return canonical_hash(manifest)


def _validate_manifest(manifest: object) -> None:
    if type(manifest) is not dict or manifest.get("schema") != "campaign/v3":
        raise ValueError("unknown preregistration")
    clients = _validate_clients(manifest.get("clients"))
    capabilities = manifest.get("capabilities")
    if type(capabilities) is not dict or set(capabilities) != set(PROFILES):
        raise ValueError("invalid capability bindings")
    _checked_capabilities(clients, list(capabilities.values()))
    expected = [
        dict(
            case=case,
            client=client,
            prediction=hypothesis(case, client),
            wrapper_positive_control=client["profile"] == "narrow",
        )
        for case in CASES
        for client in clients
    ]
    if canonical_hash(manifest.get("rows")) != canonical_hash(expected):
        raise ValueError("campaign rows differ from registered clients or fixed cases")
    operations = manifest.get("operations")
    if type(operations) is not dict or set(operations) != {c["case_id"] for c in CASES}:
        raise ValueError("invalid operation bindings")
    ids = set()
    for binding in operations.values():
        if (
            type(binding) is not dict
            or set(binding) != {"operation_id", "payload"}
            or type(binding["operation_id"]) is not str
            or not re.fullmatch("[0-9a-f]{32}", binding["operation_id"])
            or type(binding["payload"]) is not str
            or not 0 < len(binding["payload"].encode()) <= 4096
        ):
            raise ValueError("invalid operation identity or synthetic payload")
        try:
            payload = json.loads(binding["payload"])
        except ValueError as e:
            raise ValueError("operation payload must contain its identity") from e
        if (
            type(payload) is not dict
            or payload.get("operation_id") != binding["operation_id"]
            or binding["operation_id"] in ids
        ):
            raise ValueError("operation identity/payload mismatch or reused operation")
        ids.add(binding["operation_id"])


def evaluate(manifest_path: Path | str, output: Path | str) -> _Record:
    path = Path(manifest_path).resolve()
    raw = path.read_bytes()
    manifest = json.loads(raw)
    _validate_manifest(manifest)
    root = Path(__file__).resolve().parents[1]
    rel = path.relative_to(root).as_posix()
    # A file hash alone cannot establish preregistration. Require actual local
    # Git history containing these exact bytes before the first measurement.
    # Run local Git for repository binding checks with arguments and no shell.
    commit = subprocess.check_output(  # noqa: S603
        # Git is an intentional PATH dependency; arguments run without a shell.
        # Git is an intentional PATH dependency; arguments run without a shell.
        ["git", "log", "-1", "--format=%H", "--", rel],  # noqa: S607
        cwd=root,
        text=True,  # noqa: S607
    ).strip()
    # Run local Git for repository binding checks with arguments and no shell. Git is an intentional PATH dependency; arguments run without a shell.
    if not commit or subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=root) != raw:  # noqa: S603, S607
        raise ValueError("predictions must be locally committed before executing")
    fingerprints = source_fingerprints(manifest["clients"])
    if fingerprints != manifest["source_sha256"]:
        raise ValueError("source or executable changed after freezing predictions")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "manifest.json", manifest)
    rows: list[_Record] = []
    for index, item in enumerate(manifest["rows"]):
        binding = manifest["operations"][item["case"]["case_id"]]
        operation = Operation(binding["operation_id"], binding["payload"].encode())
        row: _Record = dict(
            case_id=item["case"]["case_id"],
            configuration=item["client"]["name"],
            stack=item["client"]["stack"],
            prediction=item["prediction"],
            wrapper_positive_control=item["wrapper_positive_control"],
        )
        try:
            r = run_case(item["case"], item["client"], output / f"{index:03d}", operation=operation)
            v = r["verdict"]
            differences = {
                k: dict(expected=want, observed=v.get(k))
                for k, want in item["prediction"].items()
                if type(want) is not type(v.get(k)) or want != v.get(k)
            }
            scenario = validate_execution(r.get("envelope", {}), item["case"])
            row.update(
                observed=v,
                mismatches=differences,
                scenario_validation=scenario,
                evidence_path=f"{index:03d}/evidence.json",
            )
        except Exception as e:
            row.update(error=repr(e))
        rows.append(row)
        write_json(output / "results.json", rows)
        write_json(output / "progress.json", dict(completed=len(rows), total=len(manifest["rows"])))
    if path.read_bytes() != raw:
        raise ValueError("preregistration manifest changed during campaign; progress retained")
    if source_fingerprints(manifest["clients"]) != manifest["source_sha256"]:
        raise ValueError("source or executable changed during campaign; progress retained")
    summary = dict(
        schema="campaign-summary/v3",
        status="completed",
        rows=len(rows),
        preregistration_commit=commit,
        manifest_sha256=canonical_hash(manifest),
        execution_failures=sum("error" in r for r in rows),
        model_mismatches=sum(bool(r.get("mismatches")) for r in rows),
        inconclusive_rows=sum(r.get("observed", {}).get("safety") == "INCONCLUSIVE" for r in rows),
        scenario_validation_failures=sum(
            not r.get("scenario_validation", {}).get("valid", False) for r in rows
        ),
        stacks=sorted({r["stack"] for r in rows}),
        configurations=len(manifest["clients"]),
        observer_comparison="not_performed_v3",
        scope=manifest["scope"],
    )
    write_json(output / "summary.json", summary)
    lines = [
        "# Phase 3 measured matrix",
        "",
        "Wrapper narrowing rows are labelled positive controls.",
        "",
        "| Case | Configuration | Safety | Completion | Copies | TCP | Mismatch |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        v = r.get("observed", {})
        lines.append(
            "| "
            + " | ".join(
                str(x)
                for x in (
                    r["case_id"],
                    r["configuration"],
                    v.get("safety", "ERROR"),
                    v.get("completion", "unknown"),
                    v.get("accepted_copies", "?"),
                    v.get("tcp_accepts", "?"),
                    bool(r.get("mismatches")),
                )
            )
            + " |"
        )
    (output / "matrix.md").write_text("\n".join(lines) + "\n")
    return summary


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capabilities", action="store_true")
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--run", action="store_true")
    p.add_argument("--registry", type=Path)
    p.add_argument("--capability-record", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.run:
        if not a.manifest:
            p.error("--run requires --manifest")
        result: object = evaluate(a.manifest, a.output)
    else:
        if not a.registry:
            p.error("--registry is required")
        clients = registry(a.registry)
        if a.capabilities:
            result = capabilities(clients, a.output)
        else:
            if not a.capability_record:
                p.error("--freeze requires --capability-record")
            result = freeze(clients, a.capability_record, a.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
