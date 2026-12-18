"""Bounded operation execution; request receipt, never mere error, gates resend."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import time
import uuid
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, cast

if TYPE_CHECKING:
    from .fault_proxy import FaultRelay
    from .fixtures_v1 import OperationServices
    from .recovery import RecoveryManager
    from .tls_server import LocalTLSServer

from .client import transfer_attempt, transfer_seeded_attempt
from .demo import write_json
from .evidence_v1 import assess
from .fixtures_v1 import collect_bundle
from .policy import validate_attempt

_Record = dict[str, Any]


class _ApprovalProvider(Protocol):
    def request(self, challenge: Mapping[str, Any], deadline: int) -> object: ...


def _event(events: list[_Record], aid: str, kind: str, **details: Any) -> None:
    events.append(
        dict(
            seq=len(events),
            monotonic_ns=time.monotonic_ns(),
            attempt_id=aid,
            connection_id=None,
            kind=kind,
            details=details,
        )
    )


def _blocked(services: OperationServices, ordinal: int, groups: Sequence[str]) -> _Record:
    aid = f"{services.operation.operation_id}:{ordinal}"
    return {
        "attempt_id": aid,
        "ordinal": ordinal,
        "endpoint_id": services.endpoint["endpoint_id"],
        "requested_groups": list(groups),
        "effective_config_sha256": None,
        "client": dict(
            started=False,
            exit_code=None,
            timed_out=False,
            num_connects=None,
            groups=[],
            certificate_result=None,
            http_status=None,
            ssl_verify_result=None,
            ack=None,
            stdout_path=None,
            stderr_path=None,
        ),
        "server": {"events": [], "complete": True},
        "wire": {"observations": [], "complete": True},
        "fault": None,
        "capture_complete": True,
        "cleanup_ok": True,
    }


def run_operation(
    spec: Mapping[str, Any],
    services: OperationServices,
    approval_provider: _ApprovalProvider | None = None,
) -> _Record:
    """The caller transfers ownership even when its operation spec is invalid."""
    try:
        return _run_operation(spec, services, approval_provider)
    finally:
        services.close()


def _execute_attempt(
    services: OperationServices,
    ordinal: int,
    endpoint_id: str,
    token: str,
    groups: Sequence[str],
    arm: str,
    aid: str,
    endpoint: Mapping[str, Any],
) -> tuple[_Record, _Record, _Record | None]:
    services.begin(ordinal, endpoint_id, token[1] if token[1] != "S" else None)
    config = services.config(groups)
    planned_ns = time.monotonic_ns()
    transfer = transfer_seeded_attempt if arm == "seeded-unguarded-v1" else transfer_attempt
    try:
        raw = transfer(config, services.context, endpoint, aid, config.output_dir)
    finally:
        services.end_attempt()
    write_json(services.output / f"client-{ordinal}.json", raw)
    current = collect_bundle(services, raw, groups, planned_ns)
    attempt = current["attempts"][0]
    fault = copy.deepcopy(cast("FaultRelay", services.relay).fault_journal)
    if fault is not None:
        fault["monotonic_ns"] = fault["monotonic_ns"] or planned_ns
        if fault["connection_id"] is not None:
            accepts = [e for e in attempt["server"]["events"] if e["kind"] == "tcp_accept"]
            fault["connection_id"] = accepts[0]["connection_id"] if len(accepts) == 1 else None
        attempt["fault"] = fault
    return current, attempt, fault


def _append_attempt_events(
    current: Mapping[str, Any], journal: list[_Record], aid: str, fault: _Record | None
) -> None:
    for event in current["controller_events"]:
        if event["kind"] == "operation_stopped":
            continue
        if event["kind"] == "attempt_planned" and any(
            e["attempt_id"] == aid and e["kind"] == "attempt_planned" for e in journal
        ):
            continue
        event["seq"] = len(journal)
        if event["kind"] == "attempt_finished" and fault:
            event["details"]["execution"] = (
                "fault_applied" if fault["action_applied"] else "fault_missed"
            )
        journal.append(event)


def _ensure_bundle(
    bundle: _Record | None,
    services: OperationServices,
    attempts: list[_Record],
    journal: list[_Record],
) -> _Record:
    if bundle is None:
        # Pre-invocation policy refusal has no invented network evidence.
        # Runtime attribution still exists even when no transfer starts.
        metadata = services.output / "container-image.raw.json"
        artifacts = (
            [
                {
                    "path": metadata.name,
                    "state": "present",
                    "sha256": hashlib.sha256(metadata.read_bytes()).hexdigest(),
                    "reason": None,
                }
            ]
            if metadata.is_file()
            else []
        )
        bundle = {
            "schema": "evidence/v1",
            "run_id": services.run_id,
            "operation": json.loads(json.dumps(dict(services.context.record), default=list)),
            "policy": services.policy,
            "registry": services.registry,
            "environment": services.environment,
            "attempts": attempts,
            "controller_events": journal,
            "artifact_manifest": artifacts,
            "cleanup_ok": services.cleanup_ok,
        }
    return bundle


def _write_controller_error(
    exc: Exception, services: OperationServices, attempts: list[_Record], journal: list[_Record]
) -> None:
    error: _Record = {"error": repr(exc), "attempts": attempts, "controller_events": journal}
    for name, capture in (
        ("server", cast("LocalTLSServer", services.server).capture_snapshot),
        ("wire", lambda: copy.deepcopy(cast("FaultRelay", services.relay).observations)),
    ):
        try:
            error[name] = capture()
        except Exception as failure:
            error[name] = None
            error.setdefault("diagnostic_errors", []).append(repr(failure))
    write_json(services.output / "controller-error.json", error)


def _plan_recovery(
    services: OperationServices,
    tokens: Sequence[str],
    approval_provider: _ApprovalProvider | None,
    journal: list[_Record],
    attempts: list[_Record],
    endpoint_id: str,
    approval: _Record | None,
) -> tuple[RecoveryManager, _Record | None, str, bool]:
    from .recovery import RecoveryManager

    recovery_manager = RecoveryManager(
        services.policy,
        services.registry,
        json.loads(json.dumps(dict(services.context.record), default=list)),
    )
    candidate = recovery_manager.select_backup()
    if candidate is None or approval_provider is None:
        return recovery_manager, approval, endpoint_id, True
    next_aid = f"{services.operation.operation_id}:2"
    next_groups = ["X25519MLKEM768"] if tokens[1][0] == "H" else ["X25519"]
    _event(
        journal,
        next_aid,
        "attempt_planned",
        endpoint_id=candidate["endpoint_id"],
        requested_groups=next_groups,
    )
    challenge = recovery_manager.challenge(candidate)
    _event(
        journal,
        next_aid,
        "approval_requested",
        nonce=challenge["nonce"],
        endpoint_id=candidate["endpoint_id"],
        expires_monotonic_ns=challenge["expires_monotonic_ns"],
    )
    print(
        f"Primary failed; verified zero receipt. Proposed backup: {candidate['hostname']}:{candidate['port']}"
    )
    response = approval_provider.request(challenge, challenge["expires_monotonic_ns"])
    approval = recovery_manager.approve(challenge, response)
    _event(
        journal,
        next_aid,
        "approval_decided",
        nonce=challenge["nonce"],
        decision=recovery_manager.last_decision,
    )
    if approval is None:
        services.endpoint = candidate
        _event(journal, next_aid, "attempt_blocked", reason="approval")
        attempts.append(_blocked(services, 2, next_groups))
        return recovery_manager, approval, endpoint_id, True
    endpoint_id = candidate["endpoint_id"]
    return recovery_manager, approval, endpoint_id, False


def _validate_or_block(
    services: OperationServices,
    ordinal: int,
    groups: Sequence[str],
    arm: str,
    endpoint: Mapping[str, Any],
    endpoint_id: str,
    aid: str,
    journal: list[_Record],
    attempts: list[_Record],
) -> bool:
    try:
        validate_attempt(
            services.policy,
            endpoint,
            groups if arm != "seeded-unguarded-v1" else services.policy["allowed_groups"],
        )
    except ValueError:
        # Recovery may already have planned this attempt before consent.
        if not any(e["attempt_id"] == aid and e["kind"] == "attempt_planned" for e in journal):
            _event(
                journal,
                aid,
                "attempt_planned",
                endpoint_id=endpoint_id,
                requested_groups=list(groups),
            )
        _event(journal, aid, "attempt_blocked", reason="policy")
        attempts.append(_blocked(services, ordinal, groups))
        return False
    return True


def _validate_operation_spec(
    spec: Mapping[str, Any], services: OperationServices
) -> tuple[Sequence[str], str, bool]:
    tokens = spec["tokens"]
    arm = spec.get("arm", "guarded-v1")
    if arm not in ("guarded-v1", "seeded-unguarded-v1", "fail-stop-v1"):
        raise ValueError("unknown execution arm")
    if (
        not tokens
        or len(tokens) > services.policy["max_attempts"]
        or any(t not in ("HS", "HR", "HD", "CS", "CR", "CD") for t in tokens)
    ):
        raise ValueError("invalid bounded token script")
    recovering = services.policy["mode"] == "recovery"
    if recovering and arm != "guarded-v1":
        raise ValueError("recovery never uses a seeded or permissive override arm")
    return tokens, arm, recovering


def _must_stop(verdict: Mapping[str, Any], services: OperationServices) -> bool:
    return (
        verdict["completion"] == "completed"
        or verdict["delivery"] != "zero"
        or verdict["safety"] != "PASS"
        or not services.cleanup_ok
    )


def _run_operation(
    spec: Mapping[str, Any],
    services: OperationServices,
    approval_provider: _ApprovalProvider | None = None,
) -> _Record:
    """Execute a frozen token script against caller-owned local services.

    seeded-unguarded-v1 is deliberately unsafe experimental code, not evidence
    of a defect in curl. Recovery always uses the guarded transport path.
    """
    tokens, arm, recovering = _validate_operation_spec(spec, services)
    attempts: list[_Record] = []
    journal: list[_Record] = []
    bundle: _Record | None = None
    approval: _Record | None = None
    endpoint_id = "primary"
    recovery_manager: RecoveryManager | None = None
    try:
        for ordinal, token in enumerate(tokens, 1):
            aid = f"{services.operation.operation_id}:{ordinal}"
            endpoint = next(
                e for e in services.registry["endpoints"] if e["endpoint_id"] == endpoint_id
            )
            services.endpoint = endpoint
            groups = ("X25519MLKEM768",) if token[0] == "H" else ("X25519",)
            if not _validate_or_block(
                services, ordinal, groups, arm, endpoint, endpoint_id, aid, journal, attempts
            ):
                break
            if approval is not None:
                services.authorize_backup(recovery_manager, approval)
                _event(journal, aid, "approval_consumed", nonce=approval["nonce"])
            current, attempt, fault = _execute_attempt(
                services, ordinal, endpoint_id, token, groups, arm, aid, endpoint
            )
            attempts.append(attempt)
            _append_attempt_events(current, journal, aid, fault)
            bundle = current
            bundle["operation"] = json.loads(json.dumps(bundle["operation"], default=list))
            bundle.update(attempts=attempts, controller_events=journal)
            verdict = assess(bundle)
            write_json(services.output / "evidence.json", bundle)
            # Unknown receipt must stop even if the client says retryable error.
            if _must_stop(verdict, services):
                break
            if arm == "fail-stop-v1":
                break
            if recovering and ordinal == 1 and len(tokens) > 1:
                recovery_manager, approval, endpoint_id, stop = _plan_recovery(
                    services, tokens, approval_provider, journal, attempts, endpoint_id, approval
                )
                if stop:
                    break
        bundle = _ensure_bundle(bundle, services, attempts, journal)
        bundle.update(attempts=attempts, controller_events=journal)
    except Exception as exc:
        _write_controller_error(exc, services, attempts, journal)
        raise
    finally:
        services.close()
    bundle["cleanup_ok"] = services.cleanup_ok
    verdict = assess(bundle)
    write_json(services.output / "evidence.json", bundle)
    write_json(services.output / "verdict.json", verdict)
    return {
        "output": str(services.output),
        "verdict": verdict,
        "bundle": bundle,
        "executed_attempts": len(attempts),
        "unexecuted_tokens": tokens[len(attempts) :],
        "seeded_control": arm == "seeded-unguarded-v1",
    }


def main() -> int:
    from .demo import ROOT
    from .fixtures_v1 import OperationServices
    from .recovery import CLIApprovalProvider

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokens", nargs="+", default=["HR", "HS"])
    parser.add_argument(
        "--arm", choices=("guarded-v1", "seeded-unguarded-v1", "fail-stop-v1"), default="guarded-v1"
    )
    parser.add_argument("--recovery", action="store_true")
    args = parser.parse_args()
    output = ROOT / "pqc_model/runs" / ("operation-" + uuid.uuid4().hex)
    services = OperationServices(
        output, max_attempts=min(3, len(args.tokens)), recovery=args.recovery
    )
    provider = None
    if args.recovery:
        endpoint = next(e for e in services.registry["endpoints"] if e["role"] == "backup")
        provider = CLIApprovalProvider(endpoint=endpoint)
    result = run_operation({"tokens": args.tokens, "arm": args.arm}, services, provider)
    print(json.dumps({k: v for k, v in result.items() if k != "bundle"}, indent=2))
    return 0 if result["verdict"]["safety"] != "INCONCLUSIVE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
