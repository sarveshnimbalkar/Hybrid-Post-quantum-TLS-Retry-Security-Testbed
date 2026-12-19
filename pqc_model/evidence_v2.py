"""V2 operation assessment, independent of model predictions.

Shares v1 structural validation and report_v1's per-connection witness rules;
this is explicit code reuse, not independent experimental reproduction. Never
rewrites a bundle or suppresses a v1 operation-classifier reason.
"""

from collections.abc import Callable, Mapping
from typing import Any, cast

from .evidence_v1 import GROUP_IDS, _ordered, validate_bundle
from .generator_v2 import ALPHABET, CAP_PROFILES, OFFER_PROFILES, server_mode
from .report_v1 import _assess_attempt

_Record = dict[str, Any]

ARMS = ("guarded-v2", "seeded-unguarded-v2", "fail-stop-v2", "http503-reference-v2")
LABELS = {"X25519MLKEM768": "H", "X25519": "C"}


def _require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _validate(envelope: object) -> tuple[_Record, _Record]:
    envelope = cast(_Record, envelope)
    _require(
        type(envelope) is dict
        and set(envelope) == {"schema", "case", "arm", "policy_name", "bundle", "trace"},
        "invalid experiment fields",
    )
    _require(
        envelope["schema"] == "experiment/v2"
        and envelope["arm"] in ARMS
        and envelope["policy_name"] in ("strict", "compat"),
        "invalid experiment configuration",
    )
    c = envelope["case"]
    _require(type(c) is dict, "invalid case")
    _require(type(c.get("case_id")) is str and bool(c["case_id"]), "missing case identity")
    ts = c.get("tokens")
    _require(
        type(ts) is list and 1 <= len(ts) <= 3 and all(t in ALPHABET for t in ts), "invalid tokens"
    )
    _require(
        c.get("cap_profile") in CAP_PROFILES and c.get("offer_profile") in OFFER_PROFILES,
        "invalid profiles",
    )
    server_mode(c["cap_profile"], 0, c.get("after_connections", 1))
    b = validate_bundle(envelope["bundle"])
    _require(b["policy"]["mode"] == "core", "v2 experiment requires core lifecycle")
    expected = ["X25519MLKEM768"] if envelope["policy_name"] == "strict" else list(LABELS)
    _require(
        b["policy"]["allowed_groups"] == expected, "policy name does not match immutable policy"
    )
    _require(
        type(envelope["trace"]) is list
        and len(envelope["trace"]) == len(b["attempts"])
        and 0 < len(b["attempts"]) <= len(ts),
        "trace length mismatch",
    )
    return c, b


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def _offer_reasons(
    c: Mapping[str, Any],
    a: Mapping[str, Any],
    t: Mapping[str, Any],
    started: bool,
    accepted_before: int,
    check: Callable[[object, str], None],
) -> tuple[bool, list[str]]:
    offered = cast(list[str], t.get("offered_groups"))
    valid_offer = (
        type(offered) is list
        and bool(offered)
        and all(type(g) is str and g in GROUP_IDS for g in offered)
    )
    check(valid_offer and len(set(offered)) == len(offered), "invalid offered groups")
    if not valid_offer:
        return False, offered
    token = c["tokens"][a["ordinal"] - 1]
    first = "X25519MLKEM768" if token[0] == "H" else "X25519"
    expected = (
        [first]
        if c["offer_profile"] == "direct"
        else [first, next(g for g in LABELS if g != first)]
    )
    check(offered == expected, "offered groups disagree with case configuration")
    check(
        a["requested_groups"] == [g for g in LABELS if g in offered],
        "configured requested groups disagree with offer",
    )
    check(
        t.get("server_mode")
        == (
            server_mode(c["cap_profile"], accepted_before, c.get("after_connections", 1))
            if started
            else None
        ),
        "capability mode mismatch",
    )
    return True, offered


def _hrr_reasons(
    a: Mapping[str, Any],
    hellos: list[_Record],
    ids: list[int],
    check: Callable[[object, str], None],
    reasons: list[str],
) -> list[str]:
    obs = a["wire"]["observations"]
    hrr = bool(obs and obs[0]["hrr"])
    check(len(hellos) == (2 if hrr else 1), "HRR/ClientHello count mismatch")
    if obs and obs[0]["serverhello_seen"] and hellos:
        shares = hellos[-1].get("key_share_groups")
        check(
            type(shares) is list and obs[0]["group_id"] in shares,
            "final group lacks an actual client key share",
        )
    if hrr and len(hellos) == 2:
        selected = obs[0]["hrr_requested_group_id"]
        if selected is None:
            check(
                hellos[1].get("key_share_groups") == hellos[0].get("key_share_groups"),
                "cookie HRR changed shares",
            )
        else:
            check(
                selected in ids
                and selected not in hellos[0].get("key_share_groups", [])
                and hellos[1].get("key_share_groups") == [selected],
                "invalid HRR group switch",
            )
            if obs[0]["serverhello_seen"]:
                check(obs[0]["group_id"] == selected, "HRR/final group mismatch")
    return reasons


def _hello_reasons(
    a: Mapping[str, Any],
    t: Mapping[str, Any],
    offered: list[str],
    started: bool,
    accepts: list[_Record],
    check: Callable[[object, str], None],
    reasons: list[str],
) -> list[str]:
    hellos = t.get("client_hellos")
    check(
        type(hellos) is list and t.get("clienthello_errors") == [],
        "missing or erroneous ClientHello capture",
    )
    if not isinstance(hellos, list):
        return reasons
    if not started:
        check(not hellos and not accepts, "blocked attempt has network observations")
        return reasons
    check(bool(hellos), "started attempt lacks ClientHello observation")
    ids = [GROUP_IDS[g] for g in offered]
    for hello in hellos:
        check(
            type(hello) is dict
            and set(hello) == {"supported_groups", "key_share_groups"}
            and hello.get("supported_groups") == ids,
            "ClientHello supported groups mismatch",
        )
    if any(type(hello) is not dict for hello in hellos):
        return reasons
    if hellos:
        check(hellos[0].get("key_share_groups") == ids[:1], "initial key share mismatch")
    return _hrr_reasons(a, hellos, ids, check, reasons)


def _trace_reasons(
    c: Mapping[str, Any], a: Mapping[str, Any], t: object, accepted_before: int
) -> list[str]:
    reasons = []

    def check(ok: object, message: str) -> None:
        if not ok:
            reasons.append(message)

    check(type(t) is dict, "trace is not an object")
    if not isinstance(t, dict):
        return reasons
    check(
        set(t)
        == {
            "ordinal",
            "token",
            "server_mode",
            "offered_groups",
            "client_hellos",
            "clienthello_errors",
            "tcp_accepts",
        },
        "invalid trace fields",
    )
    check(
        t.get("ordinal") == a["ordinal"] and t.get("token") == c["tokens"][a["ordinal"] - 1],
        "trace identity mismatch",
    )
    started = a["client"]["started"]
    accepts = [e for e in a["server"]["events"] if e["kind"] == "tcp_accept"]
    check(
        type(t.get("tcp_accepts")) is int and t["tcp_accepts"] == len(accepts),
        "trace TCP count mismatch",
    )
    valid_offer, offered = _offer_reasons(c, a, t, started, accepted_before, check)
    if not valid_offer:
        return reasons
    return _hello_reasons(a, t, offered, started, accepts, check, reasons)


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def _lifecycle_binding_reasons(
    plans: list[_Record],
    own: list[_Record],
    starts: list[_Record],
    a: Mapping[str, Any],
    last_terminal: int,
    reasons: list[str],
) -> None:
    if len(plans) != 1 or plans[0]["details"] != {
        "endpoint_id": a["endpoint_id"],
        "requested_groups": a["requested_groups"],
    }:
        reasons.append("plan configuration mismatch")
    if own and own[0]["seq"] <= last_terminal:
        reasons.append("attempt precedes previous terminal")
    if starts and starts[0]["details"]["config_sha256"] != a["effective_config_sha256"]:
        reasons.append("start configuration mismatch")


def _lifecycle_kinds_match(kinds: list[str], started: bool) -> bool:
    return kinds == (
        ["attempt_planned", "transfer_started", "attempt_finished"]
        + (["operation_stopped"] if kinds and kinds[-1] == "operation_stopped" else [])
        if started
        else ["attempt_planned", "attempt_blocked"]
        + (["operation_stopped"] if kinds and kinds[-1] == "operation_stopped" else [])
    )


def _attempt_lifecycle(
    b: Mapping[str, Any],
    a: Mapping[str, Any],
    events: list[_Record],
    reasons: list[str],
    last_terminal: int,
) -> tuple[int, bool]:
    own = [e for e in events if e["attempt_id"] == a["attempt_id"]]
    kinds = [e["kind"] for e in own]
    started = a["client"]["started"]
    valid = _lifecycle_kinds_match(kinds, started)
    if not valid:
        reasons.append("invalid unique plan/start/finish lifecycle")
    plans = [e for e in own if e["kind"] == "attempt_planned"]
    starts = [e for e in own if e["kind"] == "transfer_started"]
    terminals = [e for e in own if e["kind"] in ("attempt_finished", "attempt_blocked")]
    _lifecycle_binding_reasons(plans, own, starts, a, last_terminal, reasons)
    if terminals:
        last_terminal = terminals[0]["seq"]
    if a["endpoint_id"] != b["operation"]["primary_id"]:
        reasons.append("unexpected endpoint")
    return last_terminal, started


def _resend_reasons(
    previous: tuple[_Record, bool, bool, int | None] | None, arm: str, reasons: list[str]
) -> None:
    if previous is not None:
        pw, pt, pb, ps = previous
        allowed = (
            pw["safety"] == "PASS"
            and not pb
            and (
                pw["delivery"] == "zero"
                or arm == "http503-reference-v2"
                and pt
                and ps == 503
                and pw["delivery"] == "complete"
            )
        )
        if arm == "fail-stop-v2" or not allowed:
            reasons.append("resend violates arm receipt gate")


def _execution_label(
    block: bool, fault: _Record | None, transport: bool, status: int | None, a: Mapping[str, Any]
) -> str:
    return (
        "blocked-by-guard"
        if block
        else "fault_applied"
        if fault and fault["action_applied"]
        else "http503"
        if transport and status == 503
        else "completed"
        if transport and status == 200
        else "handshake_refused"
        if any(e["kind"] == "handshake_failed" for e in a["server"]["events"])
        else "failed"
    )


def _append_attempt_result(
    v: _Record,
    b: Mapping[str, Any],
    a: Mapping[str, Any],
    t: Mapping[str, Any],
    witness: _Record,
    transport: bool,
    block: bool,
    status: int | None,
    reasons: list[str],
) -> None:
    copies = sum(
        e["kind"] == "request_accepted"
        and e["details"]
        == {
            "operation_id": b["operation"]["operation_id"],
            "payload_sha256": b["operation"]["payload_sha256"],
        }
        for e in a["server"]["events"]
    )
    v["accepted_copies"] += copies
    obs = a["wire"]["observations"]
    hrr = bool(obs and obs[0]["hrr"])
    groups = a["client"]["groups"]
    negotiated = (
        LABELS.get(groups[0])
        if len(groups) == 1
        and any(e["kind"] == "handshake_complete" for e in a["server"]["events"])
        else None
    )
    fault = a["fault"]
    execution = _execution_label(block, fault, transport, status, a)
    v["attempts"].append(
        dict(
            ordinal=a["ordinal"],
            token=t["token"],
            execution=execution,
            safety=witness["safety"],
            delivery=witness["delivery"],
            requested_groups=[LABELS[g] for g in a["requested_groups"]],
            offered_groups=[LABELS[g] for g in t["offered_groups"]],
            negotiated_group=negotiated,
            server_mode=t["server_mode"],
            hrr=hrr,
            status=status,
            fault_executed=bool(fault and fault["action_applied"]),
            receipt_positive=witness["delivery"] in ("partial", "complete"),
            transport_completed=transport,
            application_completed=bool(transport and status == 200),
        )
    )
    reasons.extend(witness["reasons"])


def _safety_label(safety: list[str], reasons: list[str], b: Mapping[str, Any]) -> str:
    return (
        "VIOLATION"
        if "VIOLATION" in safety
        else "PASS"
        if safety and all(x == "PASS" for x in safety) and not reasons and b["cleanup_ok"]
        else "INCONCLUSIVE"
    )


def _delivery_label(delivery: list[str]) -> str:
    return (
        "positive"
        if any(x in ("partial", "complete") for x in delivery)
        else "zero"
        if delivery and all(x == "zero" for x in delivery)
        else "unknown"
    )


def _aggregate_outcomes(
    v: _Record,
    b: Mapping[str, Any],
    reasons: list[str],
    accepts: int,
    blocked: bool,
    any_success: bool,
    any_503: bool,
) -> _Record:
    outcomes = v["attempts"]
    v.update(
        depth=len(outcomes),
        executed_attempts=sum(a["client"]["started"] for a in b["attempts"]),
        tcp_accepts=accepts,
        duplicate_delivery=v["accepted_copies"] > 1,
    )
    safety = [x["safety"] for x in outcomes]
    delivery = [x["delivery"] for x in outcomes]
    v["safety"] = _safety_label(safety, reasons, b)
    v["delivery"] = _delivery_label(delivery)
    v["completion"] = (
        "blocked"
        if blocked
        else "completed"
        if any_success
        else "http_error"
        if any_503
        else "uncertain"
        if v["delivery"] != "zero"
        else "failed"
    )
    if v["safety"] == "INCONCLUSIVE":
        v["completion"] = "uncertain"
    return v


def _forbidden_offer(started: bool, arm: str, b: Mapping[str, Any], a: Mapping[str, Any]) -> bool:
    return (
        started
        and arm != "seeded-unguarded-v2"
        and any(g not in b["policy"]["allowed_groups"] for g in a["requested_groups"])
    )


def assess(envelope: object) -> _Record:
    envelope = cast(_Record, envelope)
    v: _Record = dict(
        schema="verdict/v2",
        case_id=None,
        safety="INCONCLUSIVE",
        completion="uncertain",
        delivery="unknown",
        accepted_copies=0,
        duplicate_delivery=False,
        depth=0,
        executed_attempts=0,
        tcp_accepts=0,
        attempts=[],
        reasons=[],
    )
    try:
        c, b = _validate(envelope)
        v["case_id"] = c["case_id"]
        arm = envelope["arm"]
        events = b["controller_events"]
        reasons = v["reasons"]

        if not _ordered(events):
            reasons.append("controller order inconsistent")
        previous = None
        last_terminal = -1
        accepts = 0
        any_503 = False
        any_success = False
        blocked = False
        for a, t in zip(b["attempts"], envelope["trace"], strict=False):
            witness, transport, block = _assess_attempt(b, a)
            last_terminal, started = _attempt_lifecycle(b, a, events, reasons, last_terminal)
            _resend_reasons(previous, arm, reasons)
            if _forbidden_offer(started, arm, b, a):
                reasons.append("guard invoked forbidden group configuration")
            reasons.extend(_trace_reasons(c, a, t, accepts))
            accepts += len([e for e in a["server"]["events"] if e["kind"] == "tcp_accept"])
            status = a["client"]["http_status"]
            any_503 |= transport and status == 503
            any_success |= transport and status == 200
            blocked = block
            _append_attempt_result(v, b, a, t, witness, transport, block, status, reasons)
            previous = (witness, transport, block, status)
        if any(e["kind"] == "operation_stopped" for e in events[:-1]):
            reasons.append("activity follows operation stop")
        return _aggregate_outcomes(v, b, reasons, accepts, blocked, any_success, any_503)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
    ) as exc:
        v["reasons"].append("invalid or unsupported evidence: " + str(exc))
        if any(a.get("safety") == "VIOLATION" for a in v["attempts"]):
            v["safety"] = "VIOLATION"
        return v
