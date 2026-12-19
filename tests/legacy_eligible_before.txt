"""POSTHOC 2026-12-06 eligibility-only unlinked analysis, not preregistered.

Validator copied from frozen compare_v4; no classifier imports or network calls.
Receipt attribution is withheld from policy inference. Connection handshake
binding and complete zero-receipt lifecycle validation remain available.
"""

from typing import Any, TypedDict, cast


class PosthocVerdict(TypedDict):
    safety: str
    linkage: bool
    analysis_version: str
    reasons: list[str]


def _number(value: object, low: int = 0, high: int = 2**63 - 1) -> bool:
    return type(value) is int and low <= value <= high


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def classify(envelope: object, parsed: object) -> PosthocVerdict:  # noqa: C901
    """Return the posthoc unlinked outcome under fresh TLS 1.3/no-0RTT scope."""
    result: PosthocVerdict = dict(
        safety="INCONCLUSIVE",
        linkage=False,
        analysis_version="eligible-unlinked-posthoc-2026-12-07-hardened",
        reasons=[],
    )
    try:
        # Retain the original caught exceptions for malformed non-object input.
        envelope = cast(dict[str, Any], envelope)
        policy = envelope["allowed_group_ids"]
        events = envelope["server_capture"]["events"]
        wires = envelope["wire"]["observations"]
        op = envelope["operation_id"]
        if (
            type(policy) is not list
            or not policy
            or not all(_number(g, 0, 65535) for g in policy)
            or type(events) is not list
            or type(wires) is not list
            or type(parsed) is not list
            or type(op) is not str
            or not op
        ):
            raise ValueError("invalid observation contract")
        complete = (
            envelope["server_capture"]["complete"] is True
            and envelope["wire"]["complete"] is True
            and envelope["cleanup_ok"] is True
        )
        valid = complete
        all_groups = []
        positive = False
        seen_ports = set()
        seen_cids = set()
        accepts = [e for e in events if e["kind"] == "tcp_accept"]
        if not accepts or len(accepts) != len(wires) or len(wires) != len(parsed):
            valid = False
        accepted_ids = [e["connection_id"] for e in accepts]
        wire_ids = [w["connection_id"] for w in wires]
        parsed_ids = [p["connection_id"] for p in parsed]
        identities_ok = (
            all(type(x) is str for x in accepted_ids)
            and len(set(accepted_ids)) == len(accepted_ids)
            and all(_number(x, 1) for x in wire_ids + parsed_ids)
            and len(set(wire_ids)) == len(wire_ids)
            and len(set(parsed_ids)) == len(parsed_ids)
            and set(wire_ids) == set(parsed_ids)
        )
        if not identities_ok:
            valid = False
        for ordinal, e in enumerate(events):
            if type(e.get("kind")) is not str or e["kind"] not in (
                "tcp_accept",
                "handshake_complete",
                "handshake_failed",
                "plaintext_read",
                "body_received",
                "request_accepted",
                "response_written",
                "connection_closed",
            ):
                raise ValueError("unknown capture event")
            if (
                type(e) is not dict
                or type(e["seq"]) is not int
                or e["seq"] != ordinal
                or e["attempt_id"] != op + ":1"
                or e["connection_id"] not in accepted_ids
            ):
                valid = False
        for accept in accepts:
            cid = accept["connection_id"]
            port = accept["details"]["peer_port"]
            own = [e for e in events if e["connection_id"] == cid]
            # Exact integer ports prevent malformed float/int identity joins.
            ws = [
                w
                for w in wires
                if _number(w.get("upstream_local_port"), 1, 65535)
                and w["upstream_local_port"] == port
            ]
            if (
                type(cid) is not str
                or cid in seen_cids
                or not _number(port, 1, 65535)
                or port in seen_ports
                or len(ws) != 1
            ):
                valid = False
                continue
            seen_cids.add(cid)
            seen_ports.add(port)
            if not identities_ok:
                continue
            ps = [p for p in parsed if p.get("connection_id") == ws[0]["connection_id"]]
            if len(ps) != 1:
                valid = False
                continue
            extracted = ps[0]
            group = extracted.get("selected_group")
            known = (
                extracted.get("status") == "observed"
                and extracted.get("errors") == []
                and _number(group, 0, 65535)
            )
            reads = [e for e in own if e["kind"] == "plaintext_read"]
            total = 0
            read_ok = True
            for read in reads:
                d = read["details"]
                size = d.get("byte_count")
                cum = d.get("cumulative_count")
                if not _number(size, 1) or not _number(cum) or cum != total + size:
                    read_ok = False
                    break
                total += size
            hs = [e for e in own if e["kind"] == "handshake_complete"]
            full = (
                len(hs) == 1
                and hs[0]["details"].get("tls_version") == "TLSv1.3"
                and hs[0]["details"].get("session_reused") is False
            )
            closes = [e for e in own if e["kind"] == "connection_closed"]
            closed = (
                len(closes) == 1
                and own[-1] is closes[0]
                and closes[0]["details"].get("capture_complete") is True
                and closes[0]["details"].get("capture_started") is True
                and type(closes[0]["details"].get("plaintext_total")) is int
                and closes[0]["details"]["plaintext_total"] == total
            )
            identity = all(e["attempt_id"] == op + ":1" for e in own)
            failed = [e for e in own if e["kind"] == "handshake_failed"]
            if full:
                lifecycle = (
                    not failed
                    and own[0]["seq"] < hs[0]["seq"]
                    and closed
                    and hs[0]["seq"] < closes[0]["seq"]
                )
            else:
                lifecycle = (
                    not hs
                    and len(failed) == 1
                    and closed
                    and total == 0
                    and own[0]["seq"] < failed[0]["seq"] < closes[0]["seq"]
                    and closes[0]["details"].get("terminal_reason") == "handshake_failed"
                )
            local_ok = (
                read_ok
                and identity
                and lifecycle
                and own[0] is accept
                and ws[0].get("relay_closed") is True
            )
            if total > 0:
                positive = True
                ordered = full and all(e["seq"] > hs[0]["seq"] for e in reads)
                local_ok &= known and ordered
            elif not full:
                local_ok &= any(e["kind"] == "handshake_failed" for e in own)
            if full:
                all_groups.append(group if known else None)
            if not local_ok or not closed:
                valid = False
        # Policy inference uses only aggregate positivity and eligible groups.
        # It never selects a group's receipt count or infers cardinality.
        groups_known = bool(all_groups) and all(g is not None for g in all_groups)
        if valid and not positive:
            result["safety"] = "PASS"
        elif valid and positive and groups_known:
            if all(g in policy for g in all_groups):
                result["safety"] = "PASS"
            elif all(g not in policy for g in all_groups):
                result["safety"] = "VIOLATION"
        if result["safety"] == "INCONCLUSIVE":
            result["reasons"].append(
                "posthoc eligible-connection evidence incomplete or receipt/group attribution ambiguous"
            )
    except (KeyError, ValueError, TypeError, AttributeError, IndexError) as e:
        result["reasons"].append("invalid evidence: " + str(e))
    return result
