"""Descriptive repeat counts and Wilson intervals; no assumed sample size."""

from collections import Counter
from collections.abc import Iterable, Mapping
from math import sqrt
from typing import Any

FIELDS = ("safety", "completion", "delivery", "tcp_accepts", "accepted_copies")


def wilson95(successes: int, trials: int) -> tuple[float, float]:
    """Two-sided 95% Wilson score interval, z=1.959963984540054."""
    if (
        type(successes) is not int
        or type(trials) is not int
        or not 0 <= successes <= trials
        or trials < 1
    ):
        raise ValueError("require integer successes and positive integer trials")
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denominator
    radius = z * sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return max(0.0, center - radius), min(1.0, center + radius)


def summarize_repeats(verdicts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize actual verdicts. Flakes disagree with the joint modal tuple.

    Ties choose the lexicographically smallest tuple. Disagreement describes
    repeat variability and is not itself a security violation. Intervals are
    descriptive binomial summaries, not evidence of independent trials.

    This is a gradual typing boundary for heterogeneous JSON verdicts and the
    nested summary. Runtime validation still requires concrete dict rows and
    checks the category strings and integer counts used by this summary.
    """
    rows = list(verdicts)
    allowed = {
        "safety": {"PASS", "VIOLATION", "INCONCLUSIVE"},
        "completion": {"completed", "http_error", "accepted", "failed", "uncertain"},
        "delivery": {"complete", "partial", "zero", "unknown"},
    }
    for row in rows:
        if type(row) is not dict or any(
            type(row.get(k)) is not str or row[k] not in values for k, values in allowed.items()
        ):
            raise ValueError("require verdict categories")
        if any(type(row.get(k)) is not int or row[k] < 0 for k in FIELDS[3:]):
            raise ValueError("require nonnegative integer connection and delivery counts")
    n = len(rows)
    joint = Counter(tuple(row[k] for k in FIELDS) for row in rows)
    mode = min(joint, key=lambda key: (-joint[key], key)) if joint else None
    flakes = n - joint[mode] if mode else 0

    def metric(count: int) -> dict[str, int | float | list[float] | None]:
        return dict(
            successes=count,
            trials=n,
            proportion=count / n if n else None,
            wilson95=list(wilson95(count, n)) if n else None,
        )

    return dict(
        n=n,
        tuple_fields=list(FIELDS),
        modal_tuple=list(mode) if mode else None,
        modal_tied=sum(v == joint[mode] for v in joint.values()) > 1 if mode else False,
        flake_count=flakes,
        counts={k: dict(Counter(row[k] for row in rows)) for k in FIELDS},
        metrics=dict(
            safety_pass=metric(sum(r["safety"] == "PASS" for r in rows)),
            safety_violation=metric(sum(r["safety"] == "VIOLATION" for r in rows)),
            completion_completed=metric(sum(r["completion"] == "completed" for r in rows)),
            delivery_complete=metric(sum(r["delivery"] == "complete" for r in rows)),
            flake=metric(flakes),
        ),
    )
