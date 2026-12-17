"""Operation-wide classification of raw local observations; no predictions.

This module deliberately does not call the v1 single-connection classifier.
Positive witnesses survive unrelated missing evidence; a negative witness needs
complete, bijectively correlated capture across the entire operation.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict, cast

# Raw observation values stay dynamic until the existing witness predicates run.
_Record = dict[str, Any]
_Check = Callable[[bool, str], bool]


class ConnectionVerdict(TypedDict):
    connection_id: str
    wire_connection_id: Any
    peer_port: Any
    group_id: int | None
    safety: str
    delivery: str
    plaintext_bytes: int | None
    accepted_copies: int
    response_status: int | None
    handshake_complete: bool
    capture_complete: bool
    reasons: list[str]


class OperationVerdict(TypedDict):
    schema: str
    operation_id: str | None
    safety: str
    completion: str
    delivery: str
    accepted_copies: int
    duplicate_delivery: bool
    tcp_accepts: int
    connections: list[ConnectionVerdict]
    reasons: list[str]


class Admission(TypedDict):
    admitted: bool
    observed_group_ids: list[int]
    required_group_ids: list[Any]


def _int(value: object, low: int = 0, high: int = 2**63 - 1) -> bool:
    return type(value) is int and low <= value <= high


def _hash(value: object) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _identity(value: object) -> bool:
    return (type(value) is str and bool(value)) or _int(value, 1)


def _client_share_matches(obs: Mapping[str, Any]) -> bool:
    """Corroborate a selected group with captured offers, never configuration.

    A redundant diagnostic name is not the authority; actual ClientHello shares
    must agree with the ServerHello, including a legitimate HRR group switch.
    """
    hellos = obs.get("client_hellos")
    if type(hellos) is not list or not 1 <= len(hellos) <= 2:
        return False
    for hello in hellos:
        if not _hello_fields_valid(hello):
            return False
    if not _hrr_shares_valid(obs, hellos):
        return False
    return (
        obs.get("serverhello_seen") is not True
        or obs.get("group_id") in hellos[-1]["key_share_groups"]
    )


def _connection(
    cid: str,
    events: list[_Record],
    wires: list[_Record],
    policy: list[int],
    operation: str,
    digest: str,
) -> ConnectionVerdict:
    reasons: list[str] = []

    def check(ok: bool, message: str) -> bool:
        if not ok:
            reasons.append(message)
        return ok

    kinds, accepts, port, bound, obs, identity_ok = _connection_binding(
        events, wires, operation, check
    )
    group = obs.get("group_id")
    shares_ok = _client_share_matches(obs)
    group_known = _selected_group_witness(bound, shares_ok, obs, group)
    _wire_diagnostics(obs, shares_ok, group, check)
    handshake, established, witness_start = _handshake_witness(
        events, kinds, accepts, bound, identity_ok, check
    )
    total, positive, valid_reads, reads = _plaintext_accounting(
        events, established, handshake, witness_start, check
    )
    closed = _capture_closure(events, kinds, total, valid_reads, reads, handshake, check)
    check(
        all(
            k
            in (
                "tcp_accept",
                "handshake_complete",
                "handshake_failed",
                "plaintext_read",
                "body_received",
                "request_accepted",
                "response_written",
                "connection_closed",
            )
            for k in kinds
        ),
        "unknown capture event",
    )
    bodies, accepted, responses, accepted_ok, status = _request_witness(
        events, operation, digest, positive, total, reads, check
    )
    if established:
        check(group_known, "full handshake lacks selected wire group")
    if not established:
        check(
            not bodies and not accepted and not responses and not reads,
            "request evidence contradicts failed handshake",
        )
    safety = _connection_safety(group_known, positive, group, policy, reasons, closed)
    delivery = _connection_delivery(accepted_ok, positive, closed, reads)
    return dict(
        connection_id=cid,
        wire_connection_id=obs.get("connection_id"),
        peer_port=port,
        group_id=cast(int, group) if group_known else None,
        safety=safety,
        delivery=delivery,
        plaintext_bytes=total if valid_reads and (reads or closed) else None,
        accepted_copies=int(accepted_ok),
        response_status=status,
        handshake_complete=established,
        capture_complete=closed,
        reasons=reasons,
    )


def assess(envelope: object) -> OperationVerdict:
    """Classify an operation-evidence/v3 envelope without mutating its sources."""
    result: OperationVerdict = dict(
        schema="verdict/v3",
        operation_id=None,
        safety="INCONCLUSIVE",
        completion="uncertain",
        delivery="unknown",
        accepted_copies=0,
        duplicate_delivery=False,
        tcp_accepts=0,
        connections=[],
        reasons=[],
    )
    reasons = result["reasons"]
    if type(envelope) is not dict:
        reasons.append("evidence must be an object")
        return result
    policy = envelope.get("allowed_group_ids")
    operation = envelope.get("operation_id")
    digest = envelope.get("payload_sha256")
    if not _envelope_identity_valid(envelope, policy, operation, digest):
        reasons.append("invalid schema, operation identity, payload hash or immutable policy")
        return result
    result["operation_id"] = cast(str, operation)
    server = envelope.get("server_capture")
    wire = envelope.get("wire")
    if type(server) is not dict or type(wire) is not dict:
        reasons.append("missing server or wire capture")
        return result
    events = server.get("events")
    observations = wire.get("observations")
    if type(events) is not list or type(observations) is not list:
        reasons.append("invalid event or observation collection")
        return result
    if (
        server.get("complete") is not True
        or wire.get("complete") is not True
        or envelope.get("cleanup_ok") is not True
    ):
        reasons.append("operation capture or cleanup is incomplete")
    if type(envelope.get("client_invocations", [])) is not list:
        reasons.append("invalid raw invocation collection")
    groups = _group_server_events(events, reasons)
    wires, ports = _collect_wire_records(observations, reasons)
    accept_ports = _validate_coverage(groups, wires, ports, reasons)
    _assess_connections(
        groups,
        wires,
        accept_ports,
        cast(list[int], policy),
        cast(str, operation),
        cast(str, digest),
        result,
        reasons,
    )
    conns = result["connections"]
    result["tcp_accepts"] = len(accept_ports)
    result["accepted_copies"] = sum(c["accepted_copies"] for c in conns)
    result["duplicate_delivery"] = result["accepted_copies"] > 1
    _aggregate_safety(result, conns, reasons)
    _aggregate_delivery(result, conns, reasons)
    _aggregate_completion(result, conns)
    return result


def capability_admission(envelopes: object, required_group_ids: object = (4588, 29)) -> Admission:
    """Separate prerequisite check: completed correlated probes for every group.

    Admission says nothing about campaign retry behavior or stack independence.
    """
    observed: set[int] = set()
    required = (
        list(cast(Sequence[Any], required_group_ids))
        if type(required_group_ids) in (list, tuple)
        else []
    )
    if type(envelopes) is not list or not required or not all(_int(g, 0, 65535) for g in required):
        return dict(admitted=False, observed_group_ids=[], required_group_ids=required)
    for envelope in envelopes:
        verdict = assess(envelope)
        if verdict["safety"] != "PASS":
            continue
        observed.update(
            cast(int, c["group_id"])
            for c in verdict["connections"]
            if c["handshake_complete"]
            and c["accepted_copies"]
            and c["response_status"] is not None
            and 200 <= c["response_status"] < 300
        )
    return dict(
        admitted=set(cast(Sequence[int], required_group_ids)) <= observed,
        observed_group_ids=sorted(observed),
        required_group_ids=list(cast(Sequence[Any], required_group_ids)),
    )


def _connection_binding(
    events: list[_Record], wires: list[_Record], operation: str, check: _Check
) -> tuple[list[str], list[_Record], Any, bool, _Record, bool]:
    kinds = [e["kind"] for e in events]
    accepts = [e for e in events if e["kind"] == "tcp_accept"]
    port = accepts[0]["details"].get("peer_port") if len(accepts) == 1 else None
    linked = [w for w in wires if _int(port, 1, 65535) and w.get("upstream_local_port") == port]
    bound = check(
        len(accepts) == 1 and _int(port, 1, 65535) and len(linked) == 1,
        "missing or ambiguous TCP port binding",
    )
    obs = linked[0] if bound else {}
    check(bool(events) and kinds[0] == "tcp_accept", "capture lacks initial TCP accept")
    # V3 represents one invocation with multiple sessions, all owned by :1.
    # Agreement among foreign events alone does not link them to this operation.
    identity_ok = check(
        all(e["attempt_id"] == operation + ":1" for e in events),
        "connection attempt does not belong to operation",
    )
    return kinds, accepts, port, bound, obs, identity_ok


def _wire_diagnostics(obs: _Record, shares_ok: bool, group: object, check: _Check) -> None:
    if obs:
        check(shares_ok, "ClientHello shares contradict or fail to corroborate selected group")
        check(_identity(obs.get("connection_id")), "invalid wire connection identity")
        check(
            type(obs.get("serverhello_seen")) is bool and type(obs.get("hrr")) is bool,
            "invalid wire flags",
        )
        check(
            obs.get("relay_closed") is True and obs.get("errors") == [],
            "wire capture incomplete or erroneous",
        )
        check(obs.get("clienthello_errors", []) == [], "ClientHello diagnostics incomplete")
        check(
            group is None if obs.get("serverhello_seen") is False else _int(group, 0, 65535),
            "invalid selected group",
        )
        requested = obs.get("hrr_requested_group_id")
        check(
            requested is None
            or (
                _int(requested, 0, 65535)
                and obs.get("hrr") is True
                and (not obs.get("serverhello_seen") or requested == group)
            ),
            "invalid HRR group binding",
        )
    return None


def _handshake_witness(
    events: list[_Record],
    kinds: list[str],
    accepts: list[_Record],
    bound: bool,
    identity_ok: bool,
    check: _Check,
) -> tuple[_Record | None, bool, bool]:
    handshakes = [e for e in events if e["kind"] in ("handshake_complete", "handshake_failed")]
    check(len(handshakes) == 1, "missing or duplicate handshake outcome")
    handshake = handshakes[0] if len(handshakes) == 1 else None
    established = bool(
        handshake
        and handshake["kind"] == "handshake_complete"
        and handshake["details"] == dict(tls_version="TLSv1.3", session_reused=False)
        and handshake["details"].get("session_reused") is False
    )
    # Casts retain the existing witness checks and malformed-input exception paths.
    witness_start = bool(
        established
        and identity_ok
        and bound
        and kinds[0] == "tcp_accept"
        and accepts[0]["seq"] < cast(_Record, handshake)["seq"]
        and accepts[0]["monotonic_ns"] <= cast(_Record, handshake)["monotonic_ns"]
    )
    if handshake and handshake["kind"] == "handshake_complete":
        check(established, "unsupported handshake or session resumption")
    return handshake, established, witness_start


def _plaintext_accounting(
    events: list[_Record],
    established: bool,
    handshake: _Record | None,
    witness_start: bool,
    check: _Check,
) -> tuple[int, bool, bool, list[_Record]]:
    total = 0
    positive = False
    valid_reads = True
    reads = [e for e in events if e["kind"] == "plaintext_read"]
    for event in reads:
        d = event["details"]
        n = d.get("byte_count")
        valid = _plaintext_read_valid(d, n, total)
        check(valid, "invalid pre-parser plaintext accounting")
        valid_reads &= valid
        if valid:
            total += n
            if (
                witness_start
                and event["seq"] > cast(_Record, handshake)["seq"]
                and event["monotonic_ns"] >= cast(_Record, handshake)["monotonic_ns"]
                and events.index(event) > events.index(cast(_Record, handshake))
            ):
                positive = True
        check(
            established and event["seq"] > cast(_Record, handshake)["seq"],
            "plaintext lacks prior full handshake",
        )
    return total, positive, valid_reads, reads


def _capture_closure(
    events: list[_Record],
    kinds: list[str],
    total: int,
    valid_reads: bool,
    reads: list[_Record],
    handshake: _Record | None,
    check: _Check,
) -> bool:
    closes = [e for e in events if e["kind"] == "connection_closed"]
    closed = False
    if len(closes) == 1:
        d = closes[0]["details"]
        closed = (
            d.get("capture_started") is True
            and d.get("capture_complete") is True
            and _int(d.get("plaintext_total"))
            and d["plaintext_total"] == total
            and d.get("terminal_reason") in ("eof", "request_complete", "handshake_failed", "error")
            and kinds[-1] == "connection_closed"
            and valid_reads
        )
        if handshake and handshake["kind"] == "handshake_failed":
            closed &= not reads and d.get("terminal_reason") == "handshake_failed"
        elif handshake and handshake["kind"] == "handshake_complete":
            closed &= d.get("terminal_reason") != "handshake_failed"
        check(closed, "incomplete or contradictory pre-parser capture closure")
    else:
        check(False, "missing or duplicate capture closure")
    return closed


def _request_witness(
    events: list[_Record],
    operation: str,
    digest: str,
    positive: bool,
    total: int,
    reads: list[_Record],
    check: _Check,
) -> tuple[list[_Record], list[_Record], list[_Record], bool, int | None]:
    bodies = [e for e in events if e["kind"] == "body_received"]
    accepted = [e for e in events if e["kind"] == "request_accepted"]
    responses = [e for e in events if e["kind"] == "response_written"]
    check(
        len(bodies) <= 1 and len(accepted) <= 1 and len(responses) <= 1,
        "duplicate request events on single-request connection",
    )
    body_ok = _body_witness(bodies, positive, total, digest, reads, check)
    receipt = dict(operation_id=operation, payload_sha256=digest)
    accepted_ok = bool(
        len(accepted) == 1
        and body_ok
        and accepted[0]["details"] == receipt
        and accepted[0]["seq"] > bodies[0]["seq"]
    )
    if accepted:
        check(accepted_ok, "acceptance lacks matching body or operation identity")
    status = _response_witness(responses, accepted, accepted_ok, operation, digest, check)
    return bodies, accepted, responses, accepted_ok, status


def _body_witness(
    bodies: list[_Record],
    positive: bool,
    total: int,
    digest: str,
    reads: list[_Record],
    check: _Check,
) -> bool:
    body_ok = False
    if bodies:
        d = bodies[0]["details"]
        body_ok = (
            positive
            and _int(d.get("byte_count"), 1, total)
            and d.get("payload_sha256") == digest
            and bodies[0]["seq"] > reads[-1]["seq"]
        )
        check(body_ok, "body identity, size or order mismatch")
    return body_ok


def _response_witness(
    responses: list[_Record],
    accepted: list[_Record],
    accepted_ok: bool,
    operation: str,
    digest: str,
    check: _Check,
) -> int | None:
    status = None
    if responses:
        d = responses[0]["details"]
        if check(
            accepted_ok
            and d.get("operation_id") == operation
            and d.get("payload_sha256") == digest
            and _int(d.get("status"), 100, 599)
            and responses[0]["seq"] > accepted[0]["seq"],
            "response lacks matching acceptance, status or order",
        ):
            status = d["status"]
    return status


def _hello_fields_valid(hello: object) -> bool:
    if type(hello) is not dict:
        return False
    groups, shares = hello.get("supported_groups"), hello.get("key_share_groups")
    # Keep explicit decision branches aligned with evidence checks.
    if (  # noqa: SIM103
        type(groups) is not list
        or not groups
        or type(shares) is not list
        or not all(_int(g, 0, 65535) for g in groups + shares)
        or len(set(groups)) != len(groups)
        or len(set(shares)) != len(shares)
        or not set(shares) <= set(groups)
    ):
        return False
    return True


def _hrr_shares_valid(obs: Mapping[str, Any], hellos: list[_Record]) -> bool:
    if obs.get("hrr") is True:
        requested = obs.get("hrr_requested_group_id")
        if obs.get("serverhello_seen") is True and len(hellos) != 2:
            return False
        if len(hellos) == 2:
            if hellos[0]["supported_groups"] != hellos[1]["supported_groups"]:
                return False
            if requested is None:
                if hellos[0]["key_share_groups"] != hellos[1]["key_share_groups"]:
                    return False
            elif (
                not _int(requested, 0, 65535)
                or requested in hellos[0]["key_share_groups"]
                or hellos[1]["key_share_groups"] != [requested]
            ):
                return False
    elif obs.get("hrr") is not False or len(hellos) != 1:
        return False
    return True


def _group_server_events(events: list[Any], reasons: list[str]) -> dict[str, list[_Record]]:
    groups: dict[str, list[_Record]] = {}
    last_time = -1
    for seq, event in enumerate(events):
        if not _server_event_valid(event):
            reasons.append("malformed server event")
            continue
        if event["seq"] != seq or event["monotonic_ns"] < last_time:
            reasons.append("server event order inconsistent")
        last_time = event["monotonic_ns"]
        groups.setdefault(event["connection_id"], []).append(event)
    return groups


def _collect_wire_records(
    observations: list[Any], reasons: list[str]
) -> tuple[list[_Record], list[Any]]:
    wires = []
    ports = []
    ids = []
    for obs in observations:
        if type(obs) is not dict:
            reasons.append("malformed wire observation")
            continue
        port = obs.get("upstream_local_port")
        identity = obs.get("connection_id")
        if not _int(port, 1, 65535) or not _identity(identity):
            reasons.append("wire identity or port missing")
        else:
            ports.append(port)
            ids.append(identity)
        wires.append(obs)
    if len(ports) != len(set(ports)) or len(ids) != len(set(ids)):
        reasons.append("duplicate wire identity or TCP port")
    return wires, ports


def _validate_coverage(
    groups: Mapping[str, list[_Record]], wires: list[_Record], ports: list[Any], reasons: list[str]
) -> list[Any]:
    accept_ports = [
        e["details"].get("peer_port")
        for evs in groups.values()
        for e in evs
        if e["kind"] == "tcp_accept"
    ]
    if any(not _int(p, 1, 65535) for p in accept_ports) or len(accept_ports) != len(
        set(p for p in accept_ports if _int(p, 1, 65535))
    ):
        reasons.append("invalid or ambiguous server peer ports")
    if len(accept_ports) != len(wires) or sorted(
        p for p in accept_ports if _int(p, 1, 65535)
    ) != sorted(ports):
        reasons.append("server/wire coverage is not bijective")
    return accept_ports


def _assess_connections(
    groups: Mapping[str, list[_Record]],
    wires: list[_Record],
    accept_ports: list[Any],
    policy: list[int],
    operation: str,
    digest: str,
    result: OperationVerdict,
    reasons: list[str],
) -> None:
    for cid, own in groups.items():
        # Remove ambiguous peer bindings before constructing positive witnesses.
        port = next((e["details"].get("peer_port") for e in own if e["kind"] == "tcp_accept"), None)
        usable = wires if _int(port, 1, 65535) and accept_ports.count(port) == 1 else []
        connection = _connection(cid, own, usable, policy, operation, digest)
        result["connections"].append(connection)
        reasons.extend(f"{cid}: {r}" for r in connection["reasons"])
    return None


def _aggregate_delivery(
    result: OperationVerdict, conns: list[ConnectionVerdict], reasons: list[str]
) -> None:
    if result["accepted_copies"]:
        result["delivery"] = "complete"
    elif any(c["delivery"] == "partial" for c in conns):
        result["delivery"] = "partial"
    elif conns and not reasons and all(c["delivery"] == "zero" for c in conns):
        result["delivery"] = "zero"
    return None


def _aggregate_completion(result: OperationVerdict, conns: list[ConnectionVerdict]) -> None:
    statuses = [c["response_status"] for c in conns]
    if any(s is not None and 200 <= s < 300 for s in statuses):
        result["completion"] = "completed"
    elif any(s is not None and s >= 400 for s in statuses):
        result["completion"] = "http_error"
    elif result["accepted_copies"]:
        result["completion"] = "accepted"
    elif result["delivery"] == "zero":
        result["completion"] = "failed"
    return None


def _plaintext_read_valid(d: _Record, n: Any, total: int) -> bool:
    return (
        _int(n, 1)
        and _int(d.get("cumulative_count"), 1)
        and d["cumulative_count"] == total + n
        and _hash(d.get("plaintext_sha256"))
    )


def _server_event_valid(event: object) -> bool | str:
    return (
        type(event) is dict
        and type(event.get("connection_id")) is str
        and event["connection_id"]
        and type(event.get("kind")) is str
        and type(event.get("details")) is dict
        and type(event.get("attempt_id")) is str
        and event["attempt_id"]
        and _int(event.get("seq"))
        and _int(event.get("monotonic_ns"))
    )


def _selected_group_witness(bound: bool, shares_ok: bool, obs: _Record, group: object) -> bool:
    group_known = (
        bound
        and shares_ok
        and obs.get("serverhello_seen") is True
        and _int(group, 0, 65535)
        and obs.get("errors") == []
    )
    return group_known


def _connection_safety(
    group_known: bool,
    positive: bool,
    group: object,
    policy: list[int],
    reasons: list[str],
    closed: bool,
) -> str:
    safety = (
        "VIOLATION"
        if group_known and positive and group not in policy
        else "PASS"
        if not reasons and closed
        else "INCONCLUSIVE"
    )
    return safety


def _connection_delivery(
    accepted_ok: bool, positive: bool, closed: bool, reads: list[_Record]
) -> str:
    delivery = (
        "complete"
        if accepted_ok
        else "partial"
        if positive
        else "zero"
        if closed and not reads
        else "unknown"
    )
    return delivery


def _envelope_identity_valid(
    envelope: Mapping[str, Any], policy: Any, operation: Any, digest: object
) -> bool | str | list[Any]:
    return (
        envelope.get("schema") == "operation-evidence/v3"
        and type(operation) is str
        and operation
        and _hash(digest)
        and type(policy) is list
        and policy
        and all(_int(g, 0, 65535) for g in policy)
        and len(set(policy)) == len(policy)
    )


def _aggregate_safety(
    result: OperationVerdict, conns: list[ConnectionVerdict], reasons: list[str]
) -> None:
    if any(c["safety"] == "VIOLATION" for c in conns):
        result["safety"] = "VIOLATION"
    elif conns and not reasons and all(c["safety"] == "PASS" for c in conns):
        result["safety"] = "PASS"
    return None
