"""Finite core script enumeration; no runtime evidence enters this module."""

from itertools import product
from typing import TypedDict

ALPHABET = ("HS", "HR", "HD", "CS", "CR", "CD")


class GeneratedCase(TypedDict):
    case_id: str
    tokens: list[str]


def enumerate_cases(k: int) -> list[GeneratedCase]:
    """Keep all nonempty words up to k, pruning only a non-final S."""
    if type(k) is not int or k not in (1, 2, 3):
        raise ValueError("bound must be an integer from 1 through 3")
    return [
        {"case_id": f"v1-k{k}-" + "_".join(tokens), "tokens": list(tokens)}
        for depth in range(1, k + 1)
        for tokens in product(ALPHABET, repeat=depth)
        if all(token[1] != "S" for token in tokens[:-1])
    ]


def enumeration_counts(k: int) -> dict[str, int]:
    kept = len(enumerate_cases(k))
    raw = sum(6**depth for depth in range(1, k + 1))
    return {"raw": raw, "kept": kept, "pruned": raw - kept}
