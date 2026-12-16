"""Simple independent linkage baselines using Scapy extraction and server reads.

No v1/v2/v3 classifier or model supplies decisions. These intentionally limited
baselines do not claim independent capture, ground truth or a novel verifier.
"""

import copy


def _number(value, low=0, high=2**63 - 1):
    return type(value) is int and low <= value <= high


def classify(envelope, parsed, *, linkage):
    """Return an operation outcome with or without request/session linkage."""
    result = dict(safety="INCONCLUSIVE", linkage=linkage, reasons=[])
    try:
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
            or type(linkage) is not bool
        ):
            raise ValueError("invalid observation contract")
        complete = (
            envelope["server_capture"]["complete"] is True
            and envelope["wire"]["complete"] is True
            and envelope["cleanup_ok"] is True
        )
        valid = complete
        outcomes = []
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
            # Float/int equality is not sufficient evidence of a socket identity.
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
                and type(closes[0]["details"].get("plaintext_total")) is int
                and closes[0]["details"]["plaintext_total"] == total
            )
            identity = all(e["attempt_id"] == op + ":1" for e in own)
            local_ok = (
                read_ok and identity and own[0] is accept and ws[0].get("relay_closed") is True
            )
            if total > 0:
                positive = True
                ordered = full and all(e["seq"] > hs[0]["seq"] for e in reads)
                if linkage and local_ok and known and ordered and group not in policy:
                    outcomes.append("VIOLATION")
                local_ok &= known and ordered
            elif not full:
                local_ok &= any(e["kind"] == "handshake_failed" for e in own)
            if known:
                all_groups.append(group)
            if not local_ok or not closed:
                valid = False
        if linkage and "VIOLATION" in outcomes:
            result["safety"] = "VIOLATION"
        elif (
            not linkage
            and valid
            and positive
            and len(all_groups) == len(accepts)
            and all(g not in policy for g in all_groups)
        ):
            # No join is needed when every possible delivery session violates.
            result["safety"] = "VIOLATION"
        elif valid and (
            not positive
            or linkage
            or (len(all_groups) == len(accepts) and all(g in policy for g in all_groups))
        ):
            result["safety"] = "PASS"
        if result["safety"] == "INCONCLUSIVE":
            result["reasons"].append(
                "insufficient complete linked evidence or ambiguous receipt/group attribution"
            )
    except (KeyError, ValueError, TypeError, AttributeError, IndexError) as e:
        result["reasons"].append("invalid evidence: " + str(e))
    return result


def comparison_counts(reference, observed):
    """Confusion counts relative to a named reference, not asserted ground truth."""
    if len(reference) != len(observed):
        raise ValueError("comparison populations differ")
    labels = {"PASS", "VIOLATION", "INCONCLUSIVE"}
    if any(x not in labels for x in reference + observed):
        raise ValueError("invalid outcome")
    return dict(
        rows=len(reference),
        false_safe=sum(a == "VIOLATION" and b == "PASS" for a, b in zip(reference, observed)),
        false_violation=sum(a == "PASS" and b == "VIOLATION" for a, b in zip(reference, observed)),
        inconclusive=sum(b == "INCONCLUSIVE" for b in observed),
        agreements=sum(a == b for a, b in zip(reference, observed)),
        reference="project operation assessor; not independent ground truth",
    )


def ablation_suite(envelope, parsed):
    """Withhold fields on copies; conditional observations, not universal proof."""
    results = dict(
        full_linkage=classify(envelope, parsed, linkage=True),
        without_linkage=classify(envelope, parsed, linkage=False),
    )
    e, p = copy.deepcopy(envelope), copy.deepcopy(parsed)
    for row in p:
        row.update(
            selected_group=None, status="unknown", errors=["negotiated-group field withheld"]
        )
    results["without_negotiated_group"] = classify(e, p, linkage=True)
    e, p = copy.deepcopy(envelope), copy.deepcopy(parsed)
    e["server_capture"]["events"] = [
        row
        for row in e["server_capture"]["events"]
        if row["kind"]
        not in ("plaintext_read", "body_received", "request_accepted", "response_written")
    ]
    for ordinal, row in enumerate(e["server_capture"]["events"]):
        row["seq"] = ordinal
    results["without_plaintext_receipt"] = classify(e, p, linkage=True)
    e, p = copy.deepcopy(envelope), copy.deepcopy(parsed)
    for row in e["server_capture"]["events"]:
        if row["kind"] == "plaintext_read":
            row["details"].pop("byte_count", None)
            row["details"].pop("cumulative_count", None)
    results["without_partial_receipt_counts"] = classify(e, p, linkage=True)
    e, p = copy.deepcopy(envelope), copy.deepcopy(parsed)
    e["server_capture"]["complete"] = False
    e["wire"]["complete"] = False
    results["without_capture_completeness"] = classify(e, p, linkage=True)
    return results
