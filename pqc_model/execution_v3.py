"""Observed scenario execution checks, independent of safety and predictions.

Only accepted connections consume script positions. A client stopping before
the script ends is permitted; a missed fault on an accepted connection is not.
Historical envelopes without actual capability events remain unverified.
"""

from collections.abc import Callable, Mapping
from typing import Any, TypedDict, cast

_Record = dict[str, Any]
_Require = Callable[[bool, str], None]


class ExecutionValidation(TypedDict):
    valid: bool
    reasons: list[str]


def _integer(value: object, low: int = 0, high: int | None = None) -> bool:
    return type(value) is int and value >= low and (high is None or value <= high)


def _valid_case(script: object, profile: object, threshold: object) -> bool:
    return not (
        type(script) is not list
        or not 1 <= len(script) <= 3
        or any(type(t) is not str or t not in ("S", "R", "D", "5") for t in script)
        or profile not in ("stable-both", "hybrid-off", "hybrid-on")
        or not _integer(threshold, 1)
    )


def _valid_collections(events: object, observations: object, caps: object) -> bool:
    return not (
        type(events) is not list
        or any(type(e) is not dict for e in events)
        or type(observations) is not list
        or any(type(o) is not dict for o in observations)
        or type(caps) is not list
        or any(type(c) is not dict for c in caps)
    )


def _connection_identity(
    observation: _Record,
    accepted: _Record,
    expected_attempt: str | None,
    server_ids: set[str],
    peer_ports: set[int],
    require: _Require,
    label: str,
) -> tuple[object, object]:
    details = accepted.get("details")
    details = details if type(details) is dict else {}
    port, cid, aid = (
        details.get("peer_port"),
        accepted.get("connection_id"),
        accepted.get("attempt_id"),
    )
    require(
        type(cid) is str and bool(cid) and cid not in server_ids,
        label + "invalid server connection ID",
    )
    if type(cid) is str:
        server_ids.add(cid)
    require(
        _integer(port, 1, 65535) and port not in peer_ports,
        label + "invalid or repeated server peer port",
    )
    if _integer(port, 1, 65535):
        peer_ports.add(cast(int, port))
    require(
        _integer(observation.get("upstream_local_port"), 1, 65535)
        and observation.get("upstream_local_port") == port,
        label + "server peer order mismatch",
    )
    require(
        expected_attempt is not None and aid == expected_attempt,
        label + "server attempt mismatch",
    )
    require(observation.get("relay_closed") is True, label + "relay capture not closed")
    return cid, aid


def _responses(
    events: list[_Record], cid: object, token: str, require: _Require, label: str
) -> None:
    if token in ("S", "5"):
        responses = [
            e
            for e in events
            if e.get("connection_id") == cid and e.get("kind") == "response_written"
        ]
        for response in responses:
            response_details = response.get("details")
            status = response_details.get("status") if type(response_details) is dict else None
            require(
                type(status) is int and status == (503 if token == "5" else 200),  # noqa: S105 - scenario token, not a credential
                label + "script response status mismatch",
            )


def _fault_identity(
    fault: _Record, observation: _Record, aid: object, token: str, require: _Require, label: str
) -> None:
    require(fault.get("token") == token, label + "fault token mismatch")
    direction = "client_to_server" if token == "R" else "server_to_client"  # noqa: S105 - scenario token
    require(fault.get("direction") == direction, label + "fault direction mismatch")
    require(
        _integer(fault.get("connection_id"), 1)
        and fault.get("connection_id") == observation["connection_id"],
        label + "fault ordinal mismatch",
    )
    require(fault.get("attempt_id") == aid, label + "fault attempt mismatch")
    require(
        type(fault.get("trigger_index")) is int and fault["trigger_index"] == 1,
        label + "invalid fault trigger index",
    )


def _fault_action(fault: _Record, require: _Require, label: str) -> None:
    require(
        fault.get("trigger_seen") is True and fault.get("action_applied") is True,
        label + "fault missed or action not applied",
    )
    require(_integer(fault.get("held_bytes"), 1), label + "fault held no trigger bytes")
    require(
        type(fault.get("forwarded_trigger_bytes")) is int and fault["forwarded_trigger_bytes"] == 0,
        label + "trigger forwarding not zero",
    )
    require(
        "error" in fault and fault["error"] is None,
        label + "fault error or missing error field",
    )


def _fault(observation: _Record, aid: object, token: str, require: _Require, label: str) -> None:
    fault = observation.get("fault")
    if token not in ("R", "D"):
        require(
            "fault" in observation and fault is None,
            label + "unexpected or missing fault journal",
        )
    elif type(fault) is not dict:
        require(False, label + "missing fault journal")
    else:
        _fault_identity(fault, observation, aid, token, require, label)
        _fault_action(fault, require, label)


def _reset(observation: _Record, token: str, require: _Require, label: str) -> None:
    if token == "R":  # noqa: S105 - scenario token, not a credential
        resets = observation.get("reset_outcomes")
        good = type(resets) is list and len(resets) == 2 and all(type(r) is dict for r in resets)
        if good:
            resets = cast(list[_Record], resets)
            good = sorted(str(r.get("side")) for r in resets) == ["client", "upstream"] and all(
                r.get("linger_set") is True
                and r.get("close_returned") is True
                and "error" in r
                and r["error"] is None
                for r in resets
            )
        require(good, label + "abortive close not verified on both sockets")


def _capability(
    cap: _Record,
    ordinal: int,
    aid: object,
    profile: str,
    threshold: int,
    listener: Any,
    require: _Require,
    label: str,
) -> Any:
    require(
        _integer(cap.get("accept_index"), 1) and cap["accept_index"] == ordinal,
        label + "capability accept ordinal mismatch",
    )
    require(cap.get("attempt_id") == aid, label + "capability attempt mismatch")
    classical = (profile == "hybrid-off" and ordinal > threshold) or (
        profile == "hybrid-on" and ordinal <= threshold
    )
    require(
        cap.get("server_mode") == ("classical" if classical else "both"),
        label + "server capability schedule mismatch",
    )
    listener_port = cap.get("listener_port")
    require(_integer(listener_port, 1, 65535), label + "invalid capability listener port")
    if listener is None:
        listener = listener_port
    require(listener_port == listener, label + "capability listener changed")
    return listener


def _expected_attempt(envelope: Mapping[str, Any]) -> str | None:
    attempt = envelope.get("operation_id")
    return attempt + ":1" if type(attempt) is str and attempt else None


def validate_execution(envelope: object, case: object) -> ExecutionValidation:
    """Return scenario eligibility and ordered reasons without changing evidence."""
    reasons: list[str] = []

    def require(condition: bool, reason: str) -> None:
        if not condition:
            reasons.append(reason)

    if type(envelope) is not dict or type(case) is not dict:
        return dict(valid=False, reasons=["malformed envelope or case"])
    script = case.get("script")
    profile, threshold = case.get("cap_profile"), case.get("after_connections", 1)
    if not _valid_case(script, profile, threshold):
        return dict(valid=False, reasons=["invalid execution case"])
    script = cast(list[str], script)
    profile = cast(str, profile)
    threshold = cast(int, threshold)
    capture, wire = envelope.get("server_capture"), envelope.get("wire")
    caps = envelope.get("capability_events")
    if type(capture) is not dict or type(wire) is not dict:
        return dict(valid=False, reasons=["missing server or wire capture"])
    events, observations = capture.get("events"), wire.get("observations")
    if not _valid_collections(events, observations, caps):
        return dict(
            valid=False,
            reasons=["missing or malformed execution observations or capability events"],
        )
    events = cast(list[_Record], events)
    observations = cast(list[_Record], observations)
    caps = cast(list[_Record], caps)
    require(capture.get("complete") is True, "incomplete server capture")
    require(wire.get("complete") is True, "incomplete wire capture")
    require(envelope.get("cleanup_ok") is True, "incomplete cleanup")
    accepts = [e for e in events if e.get("kind") == "tcp_accept"]
    require(bool(accepts), "no accepted connections")
    require(
        len(accepts) == len(observations) == len(caps), "connection or capability count mismatch"
    )
    if any(not _integer(o.get("connection_id"), 1) for o in observations):
        return dict(valid=False, reasons=reasons + ["invalid wire ordinal"])
    observations = sorted(observations, key=lambda o: o["connection_id"])
    require(
        [o["connection_id"] for o in observations] == list(range(1, len(observations) + 1)),
        "wire ordinals are not unique and contiguous",
    )
    server_ids: set[str] = set()
    peer_ports: set[int] = set()
    listener = None
    expected_attempt = _expected_attempt(envelope)
    for ordinal, (observation, accepted, cap) in enumerate(
        zip(observations, accepts, caps, strict=False), 1
    ):
        label = f"connection {ordinal}: "
        cid, aid = _connection_identity(
            observation, accepted, expected_attempt, server_ids, peer_ports, require, label
        )
        token = script[ordinal - 1] if ordinal <= len(script) else "S"
        require(observation.get("script_event") == token, label + "script event mismatch")
        _responses(events, cid, token, require, label)
        _fault(observation, aid, token, require, label)
        _reset(observation, token, require, label)
        listener = _capability(cap, ordinal, aid, profile, threshold, listener, require, label)
    return dict(valid=not reasons, reasons=reasons)
