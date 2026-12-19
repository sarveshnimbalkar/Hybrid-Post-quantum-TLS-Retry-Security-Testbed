"""Evidence comparison and escaped JSON/HTML reporting.

The per-connection observer is a static fork of the v1 witness rules, with
independent aggregation and no operation-controller lifecycle ordering checks.
It shares the strict schema validator and constants, not assess() or its labels.
This code reuse is intentional: equality is valid, and this is not independent
experimental reproduction or an implementation-diversity claim.
"""

import copy
import html
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

from .evidence_v1 import GROUP_IDS, _ordered, _uuid, validate_bundle
from .policy import canonical_hash

_Record = dict[str, Any]


def compare_expected(observed: Mapping[str, Any], expected: Mapping[str, Any]) -> _Record:
    """Compare separate labels after assessment; never mutate either input."""
    fields = ("safety", "completion", "delivery")
    differences = {
        key: {"expected": expected[key], "observed": observed.get(key)}
        for key in fields
        if key in expected and observed.get(key) != expected[key]
    }
    return {"matches": not differences, "mismatches": differences}


def compare_observers(bundle: object, expected: Mapping[str, Any] | None = None) -> _Record:
    """Give both observers defensive copies of exactly the same hashed value."""
    from .evidence_v1 import assess

    snapshot = copy.deepcopy(bundle)
    digest = canonical_hash(snapshot)
    operation = assess(copy.deepcopy(snapshot))
    connection = per_connection_assess(copy.deepcopy(snapshot))
    result: _Record = {
        "bundle_sha256": digest,
        "observer_input_sha256": {"operation-v1": digest, "per-connection-v1": digest},
        "operation-v1": operation,
        "per-connection-v1": connection,
        "agreement": all(
            operation[key] == connection[key] for key in ("safety", "completion", "delivery")
        ),
    }
    if expected is not None:
        result["expected"] = copy.deepcopy(expected)
        result["expected_comparisons"] = {
            "operation-v1": compare_expected(operation, expected),
            "per-connection-v1": compare_expected(connection, expected),
        }
    return result


def render_report(results: list[_Record] | _Record, output: Path | str) -> dict[str, str]:
    """Write reviewable records; links target existing local evidence only.

    Arbitrary record keys are retained as escaped JSON. Artifact paths may be
    supplied as evidence_path/bundle_path or a list evidence_paths. Missing files
    stay explicit text rather than plausible-looking links. Relative paths are
    resolved against the report directory, and are never executable URL schemes.
    """
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = copy.deepcopy(results)
    json_path, html_path = output / "report.json", output / "report.html"
    json_path.write_text(
        json.dumps(records, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )
    rows = []
    iterable = records if isinstance(records, list) else records.get("results", [records])
    for row in iterable:
        links = []
        paths = list(row.get("evidence_paths", []))
        paths += [row[key] for key in ("evidence_path", "bundle_path") if row.get(key)]
        for raw_path in paths:
            path = Path(str(raw_path))
            if not path.is_absolute():
                path = output / path
            path = path.resolve()
            label = html.escape(str(raw_path))
            if path.is_file():
                # Keep evidence links usable when the report tree is moved.
                href = (
                    quote(path.relative_to(output).as_posix(), safe="/")
                    if path.is_relative_to(output)
                    else path.as_uri()
                )
                links.append('<a href="' + html.escape(href, quote=True) + '">' + label + "</a>")
            else:
                links.append(label + " (unavailable)")
        # Explicit columns preserve the distinction between a prediction and
        # recorded assessment; the full record remains visible for every ordinal.
        cells = [
            row.get("case_id", ""),
            row.get("arm", ""),
            row.get("prediction", row.get("expected", {})),
            row.get("observed", row.get("comparison", {})),
        ]
        formatted = [
            html.escape(
                json.dumps(value, ensure_ascii=False)
                if isinstance(value, (dict, list))
                else str(value)
            )
            for value in cells
        ]
        rows.append(
            "<tr>"
            + "".join("<td>" + value + "</td>" for value in formatted)
            + "<td>"
            + "<br>".join(links)
            + "</td><td><pre>"
            + html.escape(json.dumps(row, indent=2, ensure_ascii=False))
            + "</pre></td></tr>"
        )
    document = (
        '<!doctype html><meta charset="utf-8"><title>Local v1 evidence report</title>'
        "<h1>Local synthetic v1 evidence</h1><p>Predictions are separate from observed evidence. "
        "Seeded controls are programmed faults, not discovered vulnerabilities.</p>"
        '<table border="1"><thead><tr><th>Case</th><th>Arm</th><th>Prediction / expected</th>'
        "<th>Observed</th><th>Evidence</th><th>Complete record</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )
    html_path.write_text(document, encoding="utf-8")
    return {"json": str(json_path), "html": str(html_path)}


# Keep historical rule and reason order pinned by frozen characterization.
def _connection_block_evidence(
    bundle: Mapping[str, Any], attempt: Mapping[str, Any]
) -> tuple[list[str], bool]:
    blocks = [
        event
        for event in bundle["controller_events"]
        if event["attempt_id"] == attempt["attempt_id"] and event["kind"] == "attempt_blocked"
    ]
    starts = [
        event
        for event in bundle["controller_events"]
        if event["attempt_id"] == attempt["attempt_id"] and event["kind"] == "transfer_started"
    ]
    reasons = []
    blocked = len(blocks) == 1 and not starts
    if attempt["client"]["started"] and blocks:
        reasons.append("started connection also claims a pre-invocation block")
    return reasons, blocked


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
        # Curl can count zero completed setups after a failed TLS handshake,
        # despite the independently linked accepted TCP socket. Positive
        # plaintext receipt still requires exactly one completed setup below.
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
    # Ordinary connection observer uses only explicit block evidence; it does
    # not infer or repair controller ordering for started connections.
    reasons, blocked = _connection_block_evidence(bundle, attempt)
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


def per_connection_assess(bundle: object) -> _Record:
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
