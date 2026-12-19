"""Independent, fail-closed assessment of normalized local evidence/v1 records.

This classifier evaluates recorded evidence; it does not reproduce a transfer.
"""

import copy
import hashlib
import json
import pathlib
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

from . import policy as policy_api

_Record = dict[str, Any]

GROUP_IDS = {"X25519MLKEM768": 4588, "X25519": 29}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX32 = re.compile(r"[0-9a-f]{32}\Z")


def _require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _keys(value: object, names: str) -> None:
    _require(type(value) is dict and set(value) == set(names.split()), "missing or unknown fields")


def _str(value: object) -> bool:
    return type(value) is str and bool(value)


def _int(value: object, minimum: int = 0, maximum: int | None = None) -> bool:
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def _hash(value: object) -> bool:
    return type(value) is str and HEX64.fullmatch(value) is not None


def _uuid(value: object) -> bool:
    return type(value) is str and HEX32.fullmatch(value) is not None


def _nullable(value: object, predicate: Callable[[Any], bool]) -> bool:
    return value is None or predicate(value)


def _groups(value: object) -> bool:
    return (
        type(value) is list
        and all(type(g) is str and g in GROUP_IDS for g in value)
        and len(set(value)) == len(value)
    )


SERVER_DETAILS: dict[str, dict[str, Callable[[Any], bool]]] = {
    "tcp_accept": {"peer_port": lambda x: _int(x, 1, 65535)},
    "handshake_complete": {"tls_version": _str, "session_reused": lambda x: type(x) is bool},
    "handshake_failed": {"reason": _str},
    "plaintext_read": {
        "byte_count": lambda x: _int(x, 1),
        "cumulative_count": lambda x: _int(x, 1),
        "plaintext_sha256": _hash,
    },
    "body_received": {"byte_count": _int, "payload_sha256": _hash},
    "request_accepted": {"operation_id": _uuid, "payload_sha256": _hash},
    "response_written": {
        "status": lambda x: _int(x, 100, 599),
        "operation_id": _uuid,
        "payload_sha256": _hash,
    },
    "connection_closed": {
        "capture_started": lambda x: type(x) is bool,
        "capture_complete": lambda x: type(x) is bool,
        "plaintext_total": _int,
        "terminal_reason": lambda x: (
            x in ("eof", "request_complete", "handshake_failed", "timeout", "fault_closed", "error")
        ),
    },
}
CONTROLLER_DETAILS: dict[str, dict[str, Callable[[Any], bool]]] = {
    "attempt_planned": {"endpoint_id": _str, "requested_groups": _groups},
    "attempt_blocked": {
        "reason": lambda x: x in ("policy", "authorization", "approval", "dependency")
    },
    "transfer_started": {"config_sha256": _hash},
    "attempt_finished": {
        "execution": lambda x: (
            x
            in ("completed", "fault_applied", "fault_missed", "transport_failed", "evidence_failed")
        )
    },
    "approval_requested": {"nonce": _uuid, "endpoint_id": _str, "expires_monotonic_ns": _int},
    "approval_decided": {
        "nonce": _uuid,
        "decision": lambda x: x in ("approved", "rejected", "expired", "invalid"),
    },
    "approval_consumed": {"nonce": _uuid},
    "operation_stopped": {
        "reason": lambda x: (
            x
            in (
                "completed",
                "bound",
                "rejected",
                "uncertain_delivery",
                "policy_block",
                "dependency",
            )
        )
    },
}


def _event(event: Mapping[str, Any], controller: bool = False) -> None:
    _keys(event, "seq monotonic_ns attempt_id connection_id kind details")
    _require(
        _int(event["seq"]) and _int(event["monotonic_ns"]) and _str(event["attempt_id"]),
        "invalid event identity or time",
    )
    _require(
        event["connection_id"] is None if controller else _str(event["connection_id"]),
        "invalid connection identity",
    )
    alternatives = CONTROLLER_DETAILS if controller else SERVER_DETAILS
    _require(type(event["kind"]) is str and event["kind"] in alternatives, "unknown event kind")
    spec = alternatives[event["kind"]]
    _require(
        type(event["details"]) is dict and set(event["details"]) == set(spec),
        "invalid event details fields",
    )
    _require(
        all(predicate(event["details"][key]) for key, predicate in spec.items()),
        "invalid event details",
    )


def _container_image_identity(container: Mapping[str, Any]) -> None:
    if container["identity_source"] == "unavailable":
        _require(
            container["image_id"] is None
            and container["metadata_sha256"] is None
            and not container["repo_digests"],
            "unavailable identity has values",
        )
    else:
        _require(
            container["identity_source"] == "host-supplied-json"
            and _str(container["image_id"])
            and re.fullmatch(r"sha256:[0-9a-f]{64}", container["image_id"])
            and _hash(container["metadata_sha256"]),
            "invalid image metadata attribution",
        )


def _container_provenance(runtime: Mapping[str, Any]) -> None:
    container = runtime["container"]
    _keys(
        container,
        "status markers image_id repo_digests identity_source metadata_sha256 verified limitations",
    )
    _require(
        container["status"]
        in ("container-detected", "container-declared", "not-container-detected")
        and container["verified"] is False
        and _str(container["limitations"]),
        "invalid container attribution",
    )
    _require(
        type(container["markers"]) is list and all(_str(m) for m in container["markers"]),
        "invalid container markers",
    )
    _require(
        type(container["repo_digests"]) is list
        and all(
            _str(d) and re.fullmatch(r".+@sha256:[0-9a-f]{64}", d)
            for d in container["repo_digests"]
        ),
        "invalid repository digests",
    )
    _container_image_identity(container)


def _runtime_file_provenance(binary: Mapping[str, Any]) -> None:
    _keys(binary, "path sha256 error")
    _require(
        _str(binary["path"])
        and (
            (_hash(binary["sha256"]) and binary["error"] is None)
            or (binary["sha256"] is None and _str(binary["error"]))
        ),
        "invalid runtime file provenance",
    )


def _runtime_provenance_contract(environment: Mapping[str, Any]) -> None:
    runtime = environment["runtime_provenance"]
    _keys(runtime, "python python_ssl_module container limitations")
    _require(_str(runtime["limitations"]), "missing provenance limits")
    for name in ("python", "python_ssl_module"):
        binary = runtime[name]
        _runtime_file_provenance(binary)
    _container_provenance(runtime)


def _environment(environment: Mapping[str, Any]) -> None:
    _require(type(environment) is dict, "invalid environment")
    fields = "binaries python_version openssl_version source_hashes monotonic_origin_ns"
    _keys(
        environment, fields + (" runtime_provenance" if "runtime_provenance" in environment else "")
    )
    if "runtime_provenance" in environment:
        _runtime_provenance_contract(environment)
    _keys(environment["binaries"], "curl openssl")
    for binary in environment["binaries"].values():
        _keys(binary, "path sha256 version")
        _require(
            _str(binary["path"]) and _hash(binary["sha256"]) and _str(binary["version"]),
            "invalid binary provenance",
        )
    _require(
        _str(environment["python_version"])
        and _str(environment["openssl_version"])
        and _int(environment["monotonic_origin_ns"]),
        "invalid environment",
    )
    _require(
        type(environment["source_hashes"]) is dict
        and bool(environment["source_hashes"])
        and all(_str(k) and _hash(v) for k, v in environment["source_hashes"].items()),
        "invalid source provenance",
    )


def _client(client: Mapping[str, Any]) -> None:
    _keys(
        client,
        "started exit_code timed_out num_connects groups certificate_result http_status ssl_verify_result ack stdout_path stderr_path",
    )
    _require(
        type(client["started"]) is bool and type(client["timed_out"]) is bool,
        "invalid client flags",
    )
    _require(
        _nullable(client["exit_code"], lambda x: type(x) is int)
        and _nullable(client["num_connects"], _int),
        "invalid client counts",
    )
    _require(
        _groups(client["groups"])
        and client["certificate_result"] in ("verified", "rejected", "unknown", None),
        "invalid client security metadata",
    )
    _require(
        _nullable(client["http_status"], lambda x: _int(x, 100, 599))
        and _nullable(client["ssl_verify_result"], _int),
        "invalid client verification/status",
    )
    _require(
        _nullable(client["stdout_path"], _str) and _nullable(client["stderr_path"], _str),
        "invalid client log paths",
    )
    if client["ack"] is not None:
        _keys(client["ack"], "operation_id payload_sha256")
        _require(
            _uuid(client["ack"]["operation_id"]) and _hash(client["ack"]["payload_sha256"]),
            "invalid acknowledgement",
        )


def _wire_observation(observation: Mapping[str, Any]) -> None:
    _keys(
        observation,
        "connection_id serverhello_seen group group_id hrr hrr_requested_group_id errors upstream_local_port relay_closed",
    )
    _require(
        _str(observation["connection_id"])
        and all(type(observation[k]) is bool for k in ("serverhello_seen", "hrr", "relay_closed")),
        "invalid wire identity/flags",
    )
    _require(
        observation["group"] is None or observation["group"] in GROUP_IDS, "invalid wire group"
    )
    _require(
        all(
            _nullable(observation[k], lambda x: _int(x, 0, 65535))
            for k in ("group_id", "hrr_requested_group_id")
        )
        and _nullable(observation["upstream_local_port"], lambda x: _int(x, 1, 65535)),
        "invalid wire numeric metadata",
    )
    _require(
        type(observation["errors"]) is list and all(type(e) is str for e in observation["errors"]),
        "invalid wire errors",
    )
    _require(
        observation["hrr"] or observation["hrr_requested_group_id"] is None,
        "HRR requested group without an observed HRR",
    )
    # An HRR key_share selection constrains the final ServerHello. A
    # cookie-only HRR has no selected group; a failed handshake may have
    # no final ServerHello at all. Neither case implies a contradiction.
    if observation["serverhello_seen"] and observation["hrr_requested_group_id"] is not None:
        _require(
            observation["hrr_requested_group_id"] == observation["group_id"],
            "HRR selected group differs from final ServerHello group",
        )


def _fault_contract(attempt: Mapping[str, Any]) -> None:
    fault = attempt["fault"]
    _keys(
        fault,
        "attempt_id connection_id token direction trigger_index trigger_seen action_applied held_bytes forwarded_trigger_bytes monotonic_ns error",
    )
    _require(
        _str(fault["attempt_id"])
        and _nullable(fault["connection_id"], _str)
        and fault["token"] in ("R", "D")
        and fault["direction"] in ("client_to_server", "server_to_client"),
        "invalid fault identity",
    )
    _require(
        _int(fault["trigger_index"], 1)
        and _int(fault["held_bytes"])
        and _int(fault["forwarded_trigger_bytes"])
        and _int(fault["monotonic_ns"])
        and type(fault["trigger_seen"]) is bool
        and type(fault["action_applied"]) is bool
        and _nullable(fault["error"], lambda x: type(x) is str),
        "invalid fault journal",
    )


def _attempt(attempt: Mapping[str, Any]) -> None:
    _keys(
        attempt,
        "attempt_id ordinal endpoint_id requested_groups effective_config_sha256 client server wire fault capture_complete cleanup_ok",
    )
    _require(
        _str(attempt["attempt_id"])
        and _int(attempt["ordinal"], 1)
        and _str(attempt["endpoint_id"])
        and _groups(attempt["requested_groups"])
        and bool(attempt["requested_groups"]),
        "invalid attempt identity/groups",
    )
    _require(
        _nullable(attempt["effective_config_sha256"], _hash), "invalid effective configuration hash"
    )
    _require(
        type(attempt["capture_complete"]) is bool and type(attempt["cleanup_ok"]) is bool,
        "invalid capture flags",
    )
    _client(attempt["client"])
    _keys(attempt["server"], "events complete")
    _keys(attempt["wire"], "observations complete")
    _require(
        type(attempt["server"]["complete"]) is bool
        and type(attempt["server"]["events"]) is list
        and type(attempt["wire"]["complete"]) is bool
        and type(attempt["wire"]["observations"]) is list,
        "invalid source containers",
    )
    for event in attempt["server"]["events"]:
        _event(event)
    for observation in attempt["wire"]["observations"]:
        _wire_observation(observation)
    if attempt["fault"] is not None:
        _fault_contract(attempt)


def _artifact_manifest(bundle: Mapping[str, Any]) -> None:
    paths = set()
    for artifact in bundle["artifact_manifest"]:
        _keys(artifact, "path state sha256 reason")
        _require(
            _str(artifact["path"])
            and artifact["path"] not in paths
            and artifact["state"] in ("present", "unavailable", "partial")
            and _nullable(artifact["reason"], lambda x: type(x) is str),
            "invalid artifact manifest",
        )
        _require(
            artifact["sha256"] is None
            if artifact["state"] == "unavailable"
            else _hash(artifact["sha256"]),
            "invalid artifact hash",
        )
        paths.add(artifact["path"])


def validate_bundle(bundle: object) -> _Record:
    """Validate finite structural schemas and immutable bindings, without I/O."""
    bundle = cast(_Record, bundle)
    _keys(
        bundle,
        "schema run_id operation policy registry environment attempts controller_events artifact_manifest cleanup_ok",
    )
    _require(
        bundle["schema"] == "evidence/v1"
        and _uuid(bundle["run_id"])
        and type(bundle["cleanup_ok"]) is bool,
        "invalid evidence schema/run",
    )
    policy_api.validate_policy(bundle["policy"])
    policy_api.validate_registry(bundle["registry"], check_files=False)
    policy_api.validate_operation(bundle["operation"], bundle["policy"], bundle["registry"])
    _environment(bundle["environment"])
    _require(
        type(bundle["attempts"]) is list
        and type(bundle["controller_events"]) is list
        and type(bundle["artifact_manifest"]) is list,
        "invalid evidence collections",
    )
    _require(len(bundle["attempts"]) <= bundle["policy"]["max_attempts"], "attempt bound exceeded")
    identities = set()
    connection_ids: set[str] = set()
    for index, attempt in enumerate(bundle["attempts"], 1):
        _attempt(attempt)
        _require(
            attempt["ordinal"] == index
            and attempt["attempt_id"] == f"{bundle['operation']['operation_id']}:{index}"
            and attempt["attempt_id"] not in identities,
            "invalid attempt ordering/binding",
        )
        identities.add(attempt["attempt_id"])
        _require(
            attempt["endpoint_id"]
            in [bundle["operation"]["primary_id"], *bundle["operation"]["backup_ids"]],
            "attempt endpoint outside operation",
        )
        own_ids = {event["connection_id"] for event in attempt["server"]["events"]} | {
            obs["connection_id"] for obs in attempt["wire"]["observations"]
        }
        _require(
            not connection_ids.intersection(own_ids), "reused connection identity across attempts"
        )
        connection_ids.update(own_ids)
    for event in bundle["controller_events"]:
        _event(event, controller=True)
        _require(event["attempt_id"] in identities, "orphan controller event")
    _artifact_manifest(bundle)
    return bundle


def _ordered(events: Sequence[Mapping[str, Any]]) -> bool:
    return all(
        a["seq"] < b["seq"] and a["monotonic_ns"] <= b["monotonic_ns"]
        for a, b in zip(events, events[1:], strict=False)
    )


def _consent_nonce_used_once(bundle: Mapping[str, Any], nonce: object) -> bool:
    # The dynamic JSON comparison is a boolean; cast preserves its exact value.
    return cast(
        bool,
        (
            sum(
                e["kind"] == "approval_consumed" and e["details"]["nonce"] == nonce
                for e in bundle["controller_events"]
            )
            == 1
        ),
    )


def _backup_consent_witness(
    bundle: Mapping[str, Any],
    attempt: Mapping[str, Any],
    events: list[_Record],
    starts: list[_Record],
) -> tuple[bool, object]:
    requests = [e for e in events if e["kind"] == "approval_requested"]
    decisions = [e for e in events if e["kind"] == "approval_decided"]
    consumptions = [e for e in events if e["kind"] == "approval_consumed"]
    valid = len(requests) == len(decisions) == len(consumptions) == len(starts) == 1
    nonce: object = None
    if valid:
        request, decision, consumption = requests[0], decisions[0], consumptions[0]
        nonce = request["details"]["nonce"]
        valid = (
            request["details"]["endpoint_id"] == attempt["endpoint_id"]
            and decision["details"] == {"nonce": nonce, "decision": "approved"}
            and consumption["details"]["nonce"] == nonce
            and request["seq"] < decision["seq"] < consumption["seq"] < starts[0]["seq"]
            and request["monotonic_ns"]
            <= consumption["monotonic_ns"]
            < request["details"]["expires_monotonic_ns"]
            and starts[0]["monotonic_ns"] < request["details"]["expires_monotonic_ns"]
        )
    return valid, nonce


# Keep historical rule and reason order pinned by frozen characterization.
def _started_lifecycle_reasons(
    bundle: Mapping[str, Any],
    attempt: Mapping[str, Any],
    starts: list[_Record],
    blocks: list[_Record],
    finishes: list[_Record],
    reasons: list[str],
) -> None:
    if attempt["ordinal"] == 1 and attempt["endpoint_id"] != bundle["operation"]["primary_id"]:
        reasons.append("initial transfer must target the original primary")
    # Keep nested evidence gates to preserve reviewable decision order.
    if bundle["policy"]["mode"] == "recovery" and attempt["ordinal"] > 1:  # noqa: SIM102
        if (
            attempt["ordinal"] != 2
            or attempt["endpoint_id"] not in bundle["operation"]["backup_ids"]
        ):
            reasons.append("recovery permits only the second authorized backup transfer")
    if len(starts) != 1 or blocks or len(finishes) != 1:
        reasons.append("started attempt lacks a unique start/finish lifecycle")
    elif (
        starts[0]["details"]["config_sha256"] != attempt["effective_config_sha256"]
        or starts[0]["seq"] >= finishes[0]["seq"]
    ):
        reasons.append("controller start configuration/order mismatch")


def _controller_plan_reasons(
    attempt: Mapping[str, Any], events: list[_Record], kinds: list[str], reasons: list[str]
) -> None:
    if kinds.count("attempt_planned") != 1 or not kinds or kinds[0] != "attempt_planned":
        reasons.append("missing or unordered attempt plan")
    else:
        plan = events[0]["details"]
        if plan != {
            "endpoint_id": attempt["endpoint_id"],
            "requested_groups": attempt["requested_groups"],
        }:
            reasons.append("controller plan disagrees with attempt")


def _prior_termination_reasons(
    bundle: Mapping[str, Any], attempt: Mapping[str, Any], events: list[_Record], reasons: list[str]
) -> None:
    if events:
        for previous in bundle["attempts"][: attempt["ordinal"] - 1]:
            preceding = [
                e for e in bundle["controller_events"] if e["attempt_id"] == previous["attempt_id"]
            ]
            terminals = [
                e for e in preceding if e["kind"] in ("attempt_finished", "attempt_blocked")
            ]
            if (
                len(terminals) != 1
                or terminals[0]["seq"] >= events[0]["seq"]
                or any(e["kind"] == "operation_stopped" for e in preceding)
            ):
                reasons.append("attempt starts before prior termination or after operation stop")
                break


def _lifecycle_events(events: list[_Record]) -> tuple[list[_Record], list[_Record], list[_Record]]:
    starts = [e for e in events if e["kind"] == "transfer_started"]
    blocks = [e for e in events if e["kind"] == "attempt_blocked"]
    finishes = [e for e in events if e["kind"] == "attempt_finished"]
    return starts, blocks, finishes


def _terminal_controller_reasons(
    attempt: Mapping[str, Any],
    events: list[_Record],
    finishes: list[_Record],
    blocks: list[_Record],
    reasons: list[str],
) -> None:
    stops = [e for e in events if e["kind"] == "operation_stopped"]
    if len(stops) > 1 or stops and (events[-1] is not stops[0]):
        reasons.append("operation stop is duplicated or precedes more controller events")
    terminal = finishes if attempt["client"]["started"] else blocks
    if terminal and any(
        e["seq"] > terminal[0]["seq"]
        for e in events
        if e["kind"] not in ("attempt_finished", "attempt_blocked", "operation_stopped")
    ):
        reasons.append("controller activity follows attempt termination")


def _prior_receipt_terminal(prior: Mapping[str, Any], completed: bool, blocked: bool) -> bool:
    return prior["safety"] != "PASS" or prior["delivery"] != "zero" or completed or blocked


def _controller_reasons(
    bundle: Mapping[str, Any], attempt: Mapping[str, Any]
) -> tuple[list[str], bool]:
    events = [e for e in bundle["controller_events"] if e["attempt_id"] == attempt["attempt_id"]]
    reasons = []
    kinds = [e["kind"] for e in events]
    if not _ordered(bundle["controller_events"]):
        reasons.append("controller sequence or monotonic order is inconsistent")
    _controller_plan_reasons(attempt, events, kinds, reasons)
    _prior_termination_reasons(bundle, attempt, events, reasons)
    starts, blocks, finishes = _lifecycle_events(events)
    if attempt["client"]["started"]:
        _started_lifecycle_reasons(bundle, attempt, starts, blocks, finishes, reasons)
        for previous in bundle["attempts"][: attempt["ordinal"] - 1]:
            prior, completed, blocked = _assess_attempt(bundle, previous)
            if _prior_receipt_terminal(prior, completed, blocked):
                reasons.append(
                    "resend lacks prior verified zero receipt or follows a terminal block"
                )
                break
        if attempt["endpoint_id"] in bundle["operation"]["backup_ids"]:
            valid, nonce = _backup_consent_witness(bundle, attempt, events, starts)
            if valid:
                valid = _consent_nonce_used_once(bundle, nonce)
            if not valid:
                reasons.append("backup transfer lacks ordered, unexpired, one-use bound consent")
    elif len(blocks) != 1 or starts or finishes:
        reasons.append("unstarted attempt lacks an explicit pre-invocation block")
    _terminal_controller_reasons(attempt, events, finishes, blocks, reasons)
    return reasons, bool(blocks)


# Keep historical rule and reason order pinned by frozen characterization.
def _assess_blocked_attempt(
    result: _Record,
    reasons: list[str],
    blocked: bool,
    client: Mapping[str, Any],
    server: Mapping[str, Any],
    wire: Mapping[str, Any],
    attempt: Mapping[str, Any],
) -> tuple[_Record, bool, bool]:
    nulls = (
        "exit_code",
        "num_connects",
        "certificate_result",
        "http_status",
        "ssl_verify_result",
        "ack",
        "stdout_path",
        "stderr_path",
    )
    valid = (
        blocked
        and all(client[k] is None for k in nulls)
        and client["groups"] == []
        and not client["timed_out"]
        and server == {"events": [], "complete": True}
        and wire == {"observations": [], "complete": True}
        and attempt["fault"] is None
        and attempt["capture_complete"]
        and attempt["cleanup_ok"]
    )
    if valid and not reasons:
        result.update(safety="PASS", delivery="zero")
    else:
        reasons.append("pre-invocation block encoding is incomplete")
    return result, False, valid


def _closed_receipt_valid(phase: str, details: Mapping[str, Any], total: int) -> bool:
    valid = (
        phase in ("handshake", "handshake_failed", "reading", "body", "request", "response")
        and details["plaintext_total"] == total
    )
    reason = details["terminal_reason"]
    if phase == "handshake_failed":
        valid = valid and total == 0 and reason == "handshake_failed"
    elif reason == "handshake_failed":
        valid = False
    if reason == "request_complete" and phase != "response":
        valid = False
    # A timeout/read error cannot prove absence of request plaintext,
    # even if a contradictory producer labels its capture complete.
    if total == 0 and reason in ("timeout", "error"):
        valid = False
    return valid


def _request_bound(
    phase: str, full_body: bool, details: Mapping[str, Any], acknowledgement: Mapping[str, Any]
) -> bool:
    return phase == "body" and full_body and details == acknowledgement


def _response_bound(
    phase: str, accepted: bool, details: Mapping[str, Any], acknowledgement: Mapping[str, Any]
) -> bool:
    return (
        phase == "request"
        and accepted
        and {k: details[k] for k in acknowledgement} == acknowledgement
    )


def _receipt_lifecycle(
    events: list[_Record],
    operation: Mapping[str, Any],
    acknowledgement: Mapping[str, Any],
    reasons: list[str],
) -> tuple[int, bool, bool, bool]:
    total = 0
    accepted = response = full_body = False
    phase = "initial"
    for event in events:
        kind, details = event["kind"], event["details"]
        if kind == "tcp_accept":
            valid = phase == "initial"
            phase = "accepted"
        elif kind in ("handshake_complete", "handshake_failed"):
            valid = phase == "accepted"
            phase = "handshake" if kind == "handshake_complete" else "handshake_failed"
        elif kind == "plaintext_read":
            valid = phase in ("handshake", "reading")
            total += details["byte_count"]
            valid = valid and details["cumulative_count"] == total
            phase = "reading"
        elif kind == "body_received":
            valid = phase == "reading" and details["byte_count"] <= total
            full_body = details == {
                "byte_count": operation["payload_length"],
                "payload_sha256": operation["payload_sha256"],
            }
            phase = "body"
        elif kind == "request_accepted":
            valid = _request_bound(phase, full_body, details, acknowledgement)
            accepted = valid
            phase = "request"
        elif kind == "response_written":
            valid = _response_bound(phase, accepted, details, acknowledgement)
            response = valid
            phase = "response"
        else:
            valid = _closed_receipt_valid(phase, details, total)
            phase = "closed"
        if not valid:
            reasons.append("server lifecycle, receipt binding or cumulative count is inconsistent")
    if phase != "closed":
        reasons.append("server connection is not closed")
    return total, accepted, response, full_body


def _completed_response(
    accepted: bool,
    response: bool,
    client: Mapping[str, Any],
    identity: object,
    acknowledgement: Mapping[str, Any],
    events: list[_Record],
) -> bool:
    return (
        accepted
        and response
        and client["exit_code"] == 0
        and not client["timed_out"]
        and client["ssl_verify_result"] == 0
        and identity == "verified"
        and client["ack"] == acknowledgement
        and client["http_status"]
        == next(e["details"]["status"] for e in events if e["kind"] == "response_written")
    )


def _assess_positive_attempt(
    bundle: Mapping[str, Any],
    attempt: Mapping[str, Any],
    result: _Record,
    reasons: list[str],
    client: Mapping[str, Any],
    events: list[_Record],
    observations: list[_Record],
    handshakes: list[_Record],
    full_body: bool,
    accepted: bool,
    response: bool,
    acknowledgement: Mapping[str, Any],
) -> tuple[_Record, bool, bool]:
    result["delivery"] = "complete" if full_body else "partial"
    obs = observations[0]
    group = obs["group"]
    group_known = (
        obs["serverhello_seen"]
        and group is not None
        and obs["group_id"] == GROUP_IDS[group]
        and client["groups"] == [group]
    )
    if not group_known:
        reasons.append("final group evidence is missing or contradictory")
        return result, False, False
    if group not in attempt["requested_groups"]:
        reasons.append("observed negotiated group differs from configured request")
    identity = client["certificate_result"]
    if identity == "unknown" or identity is None:
        reasons.append("certificate/hostname verification is unknown")
        return result, False, False
    if group not in bundle["policy"]["allowed_groups"] or identity == "rejected":
        result["safety"] = "VIOLATION"
        reasons.append(
            "corroborated plaintext receipt used a disallowed group or rejected identity"
        )
    elif handshakes[0]["kind"] != "handshake_complete" or handshakes[0]["details"] != {
        "tls_version": "TLSv1.3",
        "session_reused": False,
    }:
        reasons.append("fresh TLS 1.3 and verified identity are not established")
    else:
        result["safety"] = "PASS"
    completed = _completed_response(accepted, response, client, identity, acknowledgement, events)
    return result, completed, False


def _client_capture_reasons(
    client: Mapping[str, Any],
    acknowledgement: Mapping[str, Any],
    attempt: Mapping[str, Any],
    server: Mapping[str, Any],
    wire: Mapping[str, Any],
    reasons: list[str],
) -> None:
    if client["ack"] is not None and client["ack"] != acknowledgement:
        reasons.append("client acknowledgement contradicts operation identity or payload")
    if client["certificate_result"] == "verified" and client["ssl_verify_result"] not in (None, 0):
        reasons.append("client verification trace and metadata disagree")
    if (
        not attempt["cleanup_ok"]
        or not attempt["capture_complete"]
        or not server["complete"]
        or not wire["complete"]
    ):
        reasons.append("attempt capture or cleanup is incomplete")


def _single_connection_linked(
    events: list[_Record], accepts: list[_Record], obs: Mapping[str, Any], client: Mapping[str, Any]
) -> bool:
    return (
        all(e["connection_id"] == accepts[0]["connection_id"] for e in events)
        and obs["upstream_local_port"] == accepts[0]["details"]["peer_port"]
        and obs["relay_closed"]
        and not obs["errors"]
        and client["num_connects"] in (0, 1)
    )


def _connection_linkage_reasons(
    events: list[_Record],
    aid: str,
    wire: Mapping[str, Any],
    client: Mapping[str, Any],
    reasons: list[str],
) -> tuple[list[_Record], list[_Record], list[_Record]]:
    if not events or not _ordered(events) or any(e["attempt_id"] != aid for e in events):
        reasons.append("missing or inconsistent server event sequence")
    accepts = [e for e in events if e["kind"] == "tcp_accept"]
    closes = [e for e in events if e["kind"] == "connection_closed"]
    handshakes = [e for e in events if e["kind"] in ("handshake_complete", "handshake_failed")]
    observations = wire["observations"]
    linked = len(accepts) == len(closes) == len(handshakes) == len(observations) == 1
    if linked:
        obs = observations[0]
        # Curl counts completed connection setup, so a failed TLS handshake can
        # report zero despite the independently linked accepted TCP socket.
        linked = _single_connection_linked(events, accepts, obs, client)
    if not linked:
        reasons.append("server/wire/client connection linkage is incomplete or contradictory")
    return closes, handshakes, observations


def _capture_binding_reasons(
    closes: list[_Record],
    attempt: Mapping[str, Any],
    aid: str,
    events: list[_Record],
    reasons: list[str],
) -> None:
    if closes and (
        not closes[0]["details"]["capture_started"] or not closes[0]["details"]["capture_complete"]
    ):
        reasons.append("all-plaintext capture lifecycle is incomplete")
    if attempt["fault"] is not None and (
        attempt["fault"]["attempt_id"] != aid
        or (
            attempt["fault"]["connection_id"] is not None
            and attempt["fault"]["connection_id"] not in {e["connection_id"] for e in events}
        )
    ):
        reasons.append("fault journal connection binding is inconsistent")


def _set_captured_delivery(
    reasons: list[str],
    receipt_start: int,
    attempt: Mapping[str, Any],
    server: Mapping[str, Any],
    wire: Mapping[str, Any],
    result: _Record,
    full_body: bool,
    total: int,
) -> None:
    if (
        not reasons[receipt_start:]
        and attempt["cleanup_ok"]
        and attempt["capture_complete"]
        and server["complete"]
        and wire["complete"]
    ):
        result["delivery"] = "complete" if full_body else "partial" if total else "zero"


def _client_receipt_reasons(
    total: int, client: Mapping[str, Any], reasons: list[str], result: _Record
) -> None:
    if total == 0 and (client["ack"] is not None or client["http_status"] is not None):
        reasons.append("client HTTP receipt contradicts server zero-plaintext capture")
        result["delivery"] = "unknown"
    if total > 0 and client["num_connects"] != 1:
        reasons.append("positive receipt lacks one completed client connection")


def _assess_attempt(
    bundle: Mapping[str, Any], attempt: Mapping[str, Any]
) -> tuple[_Record, bool, bool]:
    reasons, blocked = _controller_reasons(bundle, attempt)
    aid = attempt["attempt_id"]
    client, server, wire = attempt["client"], attempt["server"], attempt["wire"]
    operation = bundle["operation"]
    acknowledgement = {
        "operation_id": operation["operation_id"],
        "payload_sha256": operation["payload_sha256"],
    }
    result: _Record = {
        "attempt_id": aid,
        "safety": "INCONCLUSIVE",
        "delivery": "unknown",
        "reasons": reasons,
    }
    if not client["started"]:
        return _assess_blocked_attempt(result, reasons, blocked, client, server, wire, attempt)
    _client_capture_reasons(client, acknowledgement, attempt, server, wire, reasons)
    receipt_start = len(reasons)
    events = server["events"]
    closes, handshakes, observations = _connection_linkage_reasons(
        events, aid, wire, client, reasons
    )
    total, accepted, response, full_body = _receipt_lifecycle(
        events, operation, acknowledgement, reasons
    )
    _capture_binding_reasons(closes, attempt, aid, events, reasons)
    _set_captured_delivery(reasons, receipt_start, attempt, server, wire, result, full_body, total)
    _client_receipt_reasons(total, client, reasons, result)
    # Contradictions in a witness disqualify it; unrelated attempts cannot erase it.
    if reasons:
        return result, False, False
    if total == 0:
        result.update(safety="PASS", delivery="zero")
        return result, False, False
    return _assess_positive_attempt(
        bundle,
        attempt,
        result,
        reasons,
        client,
        events,
        observations,
        handshakes,
        full_body,
        accepted,
        response,
        acknowledgement,
    )


# Keep historical rule and reason order pinned by frozen characterization.
def _aggregate_safety(
    bundle: Mapping[str, Any], verdict: _Record, outcomes: list[tuple[_Record, bool, bool]]
) -> None:
    verdict["attempt_results"] = [outcome[0] for outcome in outcomes]
    verdict["reasons"] = [
        f"{r['attempt_id']}: {reason}" for r, _, _ in outcomes for reason in r["reasons"]
    ]
    safety = [r["safety"] for r, _, _ in outcomes]
    if "VIOLATION" in safety:
        verdict["safety"] = "VIOLATION"
    elif safety and all(s == "PASS" for s in safety) and bundle["cleanup_ok"]:
        verdict["safety"] = "PASS"
    if not bundle["cleanup_ok"]:
        verdict["reasons"].append("operation cleanup is incomplete")
    if not outcomes:
        verdict["reasons"].append("no attempt evidence")


def _aggregate_delivery(verdict: _Record, outcomes: list[tuple[_Record, bool, bool]]) -> None:
    deliveries = [r["delivery"] for r, _, _ in outcomes]
    verdict["delivery"] = (
        "complete"
        if "complete" in deliveries
        else "partial"
        if "partial" in deliveries
        else "zero"
        if deliveries and all(d == "zero" for d in deliveries)
        else "unknown"
    )


def _aggregate_completion(
    bundle: Mapping[str, Any], verdict: _Record, outcomes: list[tuple[_Record, bool, bool]]
) -> _Record:
    if any(completed for _, completed, _ in outcomes):
        verdict["completion"] = "completed"
    elif (
        verdict["delivery"] in ("partial", "complete")
        or any(a["client"]["started"] for a in bundle["attempts"])
        and verdict["delivery"] == "unknown"
    ):
        verdict["completion"] = "uncertain"
    elif outcomes and any(blocked for _, _, blocked in outcomes):
        verdict["completion"] = "blocked"
    return verdict


def assess(bundle: object) -> _Record:
    """Return verdict/v1; malformed or absent evidence never raises or passes."""
    bundle = cast(_Record, bundle)
    operation_id = None
    if type(bundle) is dict and type(bundle.get("operation")) is dict:
        operation_id = bundle["operation"].get("operation_id")
        if not _uuid(operation_id):
            operation_id = None
    verdict: _Record = {
        "schema": "verdict/v1",
        "operation_id": operation_id,
        "safety": "INCONCLUSIVE",
        "completion": "failed",
        "delivery": "unknown",
        "reasons": [],
        "attempt_results": [],
    }
    try:
        validate_bundle(bundle)
        outcomes = [_assess_attempt(bundle, attempt) for attempt in bundle["attempts"]]
        _aggregate_safety(bundle, verdict, outcomes)
        _aggregate_delivery(verdict, outcomes)
        return _aggregate_completion(bundle, verdict, outcomes)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
    ) as exc:
        verdict["reasons"] = ["invalid or unsupported evidence: " + str(exc)]
        return verdict


def adapt_m1(result: object, source_path: pathlib.Path | str | None = None) -> _Record:
    """Bind a legacy JSON record to its source, retaining body-only coverage."""
    path = pathlib.Path(source_path) if source_path is not None else None
    snapshot = copy.deepcopy(result)
    if path is not None:
        raw = path.read_bytes()
        # Compare parsed content, preserving original whitespace/encoding in the
        # byte hash. Canonical JSON also avoids Python's True == 1 type alias.
        if policy_api.canonical_hash(snapshot) != policy_api.canonical_hash(json.loads(raw)):
            raise ValueError("M1 result differs from the supplied source file")
    else:
        raw = json.dumps(
            snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    return {
        "schema": "m1-import/v1",
        "coverage": "body_only",
        "source_path": str(path.resolve()) if path is not None else None,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "raw": snapshot,
    }
