"""Independent finite predictions, conditional on stated TLS/receipt assumptions."""

from typing import Any, cast

from .generator_v2 import ALPHABET, CAP_PROFILES, OFFER_PROFILES, server_mode

ARMS = ("guarded-v2", "seeded-unguarded-v2", "fail-stop-v2", "http503-reference-v2")
POLICIES = {"strict": ("H",), "compat": ("H", "C")}


def predict(case: object, policy: str = "strict", arm: str = "guarded-v2") -> dict[str, Any]:
    if policy not in POLICIES or arm not in ARMS:
        raise ValueError("unknown policy or arm")
    if type(case) is not dict:
        raise ValueError("case must be a dictionary")
    tokens = case.get("tokens", case.get("word"))
    cap = case.get("cap_profile")
    offer = case.get("offer_profile")
    threshold = case.get("after_connections", 1)
    if (
        type(tokens) is not list
        or not 1 <= len(tokens) <= 3
        or any(t not in ALPHABET for t in tokens)
    ):
        raise ValueError("invalid tokens")
    if cap not in CAP_PROFILES or offer not in OFFER_PROFILES:
        raise ValueError("invalid profiles")
    cap = cast(str, cap)
    server_mode(cap, 0, threshold)
    allowed = POLICIES[policy]
    attempts: list[dict[str, Any]] = []
    stopped = False
    copies = accepts = depth = executed = 0
    violation = False
    completion = "failed"
    for ordinal, token in enumerate(tokens, 1):
        offered = [token[0]] if offer == "direct" else [token[0], "C" if token[0] == "H" else "H"]
        requested = [token[0]] if offer == "direct" else ["H", "C"]
        row: dict[str, Any] = dict(
            ordinal=ordinal,
            token=token,
            requested_groups=requested,
            offered_groups=offered,
            server_mode=None,
            expected_hrr=None,
            execution="unexecuted",
            negotiated_group=None,
            status=None,
            fault_executed=False,
            receipt_positive=False,
            transport_completed=False,
            application_completed=False,
        )
        attempts.append(row)
        if stopped:
            continue
        depth += 1
        if arm != "seeded-unguarded-v2" and any(g not in allowed for g in offered):
            row["execution"] = "blocked-by-guard"
            completion = "blocked"
            stopped = True
            continue
        mode = server_mode(cap, accepts, threshold)
        accepts += 1
        executed += 1
        selected = (
            ("H" if "H" in offered else "C")
            if mode == "both"
            else ("C" if "C" in offered else None)
        )
        hrr = selected is not None and len(offered) == 2 and offered[0] != selected
        row.update(server_mode=mode, expected_hrr=hrr)
        if token[1] == "R":
            row.update(execution="fault_applied", fault_executed=True, expected_hrr=False)
            completion = "failed"
        elif selected is None:
            row["execution"] = "handshake_refused"
            completion = "failed"
        elif token[1] == "D":
            row.update(execution="fault_applied", fault_executed=True)
            completion = "failed"
        else:
            status = 200 if token[1] == "S" else 503
            row.update(
                execution="completed" if status == 200 else "http503",
                negotiated_group=selected,
                status=status,
                receipt_positive=True,
                transport_completed=True,
                application_completed=status == 200,
            )
            copies += 1
            violation = violation or selected not in allowed
            completion = "completed" if status == 200 else "http_error"
            stopped = status == 200 or arm != "http503-reference-v2"
        if arm == "fail-stop-v2":
            stopped = True
    if copies and completion == "failed":
        completion = "http_error"
    return dict(
        schema="prediction/v2",
        case_id=case.get("case_id"),
        policy_id=policy,
        arm=arm,
        safety="VIOLATION" if violation else "PASS",
        completion=completion,
        delivery="positive" if copies else "zero",
        accepted_copies=copies,
        duplicate_delivery=copies > 1,
        executed_attempts=executed,
        tcp_accepts=accepts,
        depth=depth,
        attempts=attempts,
    )
