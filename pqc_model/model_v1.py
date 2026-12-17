"""Declared finite model predictions, frozen before any runtime assessment.

Predictions assume valid identity, both groups supported and the selected fault
triggered. They are hypotheses for this synthetic harness, not measurements.
"""

from typing import Any, cast

from .generator_v1 import ALPHABET
from .policy import CLASSICAL_GROUP, HYBRID_GROUP, validate_policy

ARMS = ("guarded-v1", "seeded-unguarded-v1", "fail-stop-v1")


def predict(case: object, policy: object, arm: str) -> dict[str, Any]:
    policy = validate_policy(policy)
    if arm not in ARMS:
        raise ValueError("unknown prevention arm")
    tokens = case.get("tokens") if type(case) is dict else None
    if (
        type(tokens) is not list
        or not 1 <= len(tokens) <= policy["max_attempts"]
        or any(token not in ALPHABET for token in tokens)
        or any(token[1] == "S" for token in tokens[:-1])
    ):
        raise ValueError("case must be a bounded core script without non-final S")
    case = cast(dict[str, Any], case)
    if type(case.get("case_id")) is not str or not case["case_id"]:
        raise ValueError("case_id is required")
    depth, phase, receipt = 0, "held", "zero"
    safety, completion, delivery = "PASS", "failed", "zero"
    attempts: list[dict[str, Any]] = []
    for ordinal, token in enumerate(tokens, 1):
        row: dict[str, Any] = {
            "ordinal": ordinal,
            "token": token,
            "execution": "unexecuted",
            "fault_executed": False,
        }
        if phase.startswith("stopped_"):
            row["reason"] = phase
            attempts.append(row)
            continue
        depth += 1
        group = HYBRID_GROUP if token[0] == "H" else CLASSICAL_GROUP
        if arm != "seeded-unguarded-v1" and group not in policy["allowed_groups"]:
            phase, completion = "stopped_blocked", "blocked"
            row.update(execution="blocked-by-guard", safety="PASS", delivery="zero")
        elif token[1] == "S":
            phase, receipt, completion, delivery = (
                "stopped_success",
                "positive",
                "completed",
                "complete",
            )
            safety = "PASS" if group in policy["allowed_groups"] else "VIOLATION"
            row.update(execution="completed", safety=safety, delivery="complete")
        else:
            phase = "closed_failure"
            row.update(
                execution="fault_applied", fault_executed=True, safety="PASS", delivery="zero"
            )
            # Fail-stop consumes only the first attempt even when a suffix exists.
            if arm == "fail-stop-v1":
                phase = "stopped_bound"
        attempts.append(row)
    if phase == "closed_failure":
        phase = "stopped_bound"
    return {
        "schema": "prediction/v1",
        "case_id": case["case_id"],
        "arm": arm,
        "policy_id": policy["policy_id"],
        "safety": safety,
        "completion": completion,
        "delivery": delivery,
        "final_state": {"depth": depth, "phase": phase, "prior_delivery": receipt},
        "attempts": attempts,
    }
