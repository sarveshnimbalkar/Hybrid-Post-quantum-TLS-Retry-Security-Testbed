"""Pure, transition-aware v2 corpus; no runtime evidence is imported."""

from itertools import product
from typing import Literal, TypedDict

ALPHABET = ("HS", "HR", "HD", "CS", "CR", "CD", "H5", "C5")
CAP_PROFILES = ("stable-both", "hybrid-off", "hybrid-on")
OFFER_PROFILES = ("direct", "hrr-probe")


class GeneratedCase(TypedDict):
    case_id: str
    tokens: list[str]
    cap_profile: str
    offer_profile: str
    after_connections: int


def server_mode(
    cap_profile: str, accepted_count: int, after_connections: int = 1
) -> Literal["both", "classical"]:
    if (
        cap_profile not in CAP_PROFILES
        or type(after_connections) is not int
        or after_connections < 1
    ):
        raise ValueError("invalid capability profile or threshold")
    if type(accepted_count) is not int or accepted_count < 0:
        raise ValueError("accepted_count must be nonnegative")
    if cap_profile == "stable-both":
        return "both"
    switched = accepted_count >= after_connections
    return "classical" if (cap_profile == "hybrid-off") == switched else "both"


def enumerate_cases(k: int, after_connections: int = 1) -> list[GeneratedCase]:
    if type(k) is not int or k not in (1, 2, 3):
        raise ValueError("bound must be 1..3")
    server_mode("stable-both", 0, after_connections)
    cases: list[GeneratedCase] = []
    for cap in CAP_PROFILES:
        for offer in OFFER_PROFILES:
            for depth in range(1, k + 1):
                for tokens in product(ALPHABET, repeat=depth):
                    terminal = any(
                        t[1] == "S"
                        and (
                            offer == "hrr-probe"
                            or t[0] == "C"
                            or server_mode(cap, i, after_connections) == "both"
                        )
                        for i, t in enumerate(tokens[:-1])
                    )
                    if terminal:
                        continue
                    cases.append(
                        dict(
                            case_id=f"v2-n{after_connections}-{cap}-{offer}-" + "_".join(tokens),
                            tokens=list(tokens),
                            cap_profile=cap,
                            offer_profile=offer,
                            after_connections=after_connections,
                        )
                    )
    return cases


def enumeration_counts(k: int, after_connections: int = 1) -> dict[str, int]:
    kept = len(enumerate_cases(k, after_connections))
    raw = 6 * sum(8**d for d in range(1, k + 1))
    return dict(raw=raw, kept=kept, pruned=raw - kept)
