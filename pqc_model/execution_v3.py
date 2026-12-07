"""Observed scenario execution checks, independent of safety and predictions.

Only accepted connections consume script positions. A client stopping before
the script ends is permitted; a missed fault on an accepted connection is not.
Historical envelopes without actual capability events remain unverified.
"""


def validate_execution(envelope, case):
    """Return scenario eligibility and reasons without changing the evidence."""
    reasons = []

    def require(condition, reason):
        if not condition:
            reasons.append(reason)

    def integer(value, low=0, high=None):
        return type(value) is int and value >= low and (high is None or value <= high)

    if type(envelope) is not dict or type(case) is not dict:
        return dict(valid=False, reasons=["malformed envelope or case"])
    script = case.get("script")
    profile, threshold = case.get("cap_profile"), case.get("after_connections", 1)
    if (
        type(script) is not list
        or not 1 <= len(script) <= 3
        or any(type(t) is not str or t not in ("S", "R", "D", "5") for t in script)
        or profile not in ("stable-both", "hybrid-off", "hybrid-on")
        or not integer(threshold, 1)
    ):
        return dict(valid=False, reasons=["invalid execution case"])
    capture, wire = envelope.get("server_capture"), envelope.get("wire")
    caps = envelope.get("capability_events")
    if type(capture) is not dict or type(wire) is not dict:
        return dict(valid=False, reasons=["missing server or wire capture"])
    events, observations = capture.get("events"), wire.get("observations")
    if (
        type(events) is not list
        or any(type(e) is not dict for e in events)
        or type(observations) is not list
        or any(type(o) is not dict for o in observations)
        or type(caps) is not list
        or any(type(c) is not dict for c in caps)
    ):
        return dict(
            valid=False,
            reasons=["missing or malformed execution observations or capability events"],
        )
    require(capture.get("complete") is True, "incomplete server capture")
    require(wire.get("complete") is True, "incomplete wire capture")
    require(envelope.get("cleanup_ok") is True, "incomplete cleanup")
    accepts = [e for e in events if e.get("kind") == "tcp_accept"]
    require(bool(accepts), "no accepted connections")
    require(
        len(accepts) == len(observations) == len(caps), "connection or capability count mismatch"
    )
    if any(not integer(o.get("connection_id"), 1) for o in observations):
        return dict(valid=False, reasons=reasons + ["invalid wire ordinal"])
    observations = sorted(observations, key=lambda o: o["connection_id"])
    require(
        [o["connection_id"] for o in observations] == list(range(1, len(observations) + 1)),
        "wire ordinals are not unique and contiguous",
    )
    server_ids, peer_ports = set(), set()
    listener = None
    expected_attempt = envelope.get("operation_id")
    expected_attempt = (
        expected_attempt + ":1" if type(expected_attempt) is str and expected_attempt else None
    )
    for ordinal, (observation, accepted, cap) in enumerate(zip(observations, accepts, caps), 1):
        label = f"connection {ordinal}: "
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
            integer(port, 1, 65535) and port not in peer_ports,
            label + "invalid or repeated server peer port",
        )
        if integer(port, 1, 65535):
            peer_ports.add(port)
        require(
            integer(observation.get("upstream_local_port"), 1, 65535)
            and observation.get("upstream_local_port") == port,
            label + "server peer order mismatch",
        )
        require(
            expected_attempt is not None and aid == expected_attempt,
            label + "server attempt mismatch",
        )
        require(observation.get("relay_closed") is True, label + "relay capture not closed")
        token = script[ordinal - 1] if ordinal <= len(script) else "S"
        require(observation.get("script_event") == token, label + "script event mismatch")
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
                    type(status) is int and status == (503 if token == "5" else 200),
                    label + "script response status mismatch",
                )
        fault = observation.get("fault")
        if token not in ("R", "D"):
            require(
                "fault" in observation and fault is None,
                label + "unexpected or missing fault journal",
            )
        elif type(fault) is not dict:
            require(False, label + "missing fault journal")
        else:
            require(fault.get("token") == token, label + "fault token mismatch")
            direction = "client_to_server" if token == "R" else "server_to_client"
            require(fault.get("direction") == direction, label + "fault direction mismatch")
            require(
                integer(fault.get("connection_id"), 1)
                and fault.get("connection_id") == observation["connection_id"],
                label + "fault ordinal mismatch",
            )
            require(fault.get("attempt_id") == aid, label + "fault attempt mismatch")
            require(
                type(fault.get("trigger_index")) is int and fault["trigger_index"] == 1,
                label + "invalid fault trigger index",
            )
            require(
                fault.get("trigger_seen") is True and fault.get("action_applied") is True,
                label + "fault missed or action not applied",
            )
            require(integer(fault.get("held_bytes"), 1), label + "fault held no trigger bytes")
            require(
                type(fault.get("forwarded_trigger_bytes")) is int
                and fault["forwarded_trigger_bytes"] == 0,
                label + "trigger forwarding not zero",
            )
            require(
                "error" in fault and fault["error"] is None,
                label + "fault error or missing error field",
            )
        if token == "R":
            resets = observation.get("reset_outcomes")
            good = (
                type(resets) is list and len(resets) == 2 and all(type(r) is dict for r in resets)
            )
            if good:
                good = sorted(str(r.get("side")) for r in resets) == ["client", "upstream"] and all(
                    r.get("linger_set") is True
                    and r.get("close_returned") is True
                    and "error" in r
                    and r["error"] is None
                    for r in resets
                )
            require(good, label + "abortive close not verified on both sockets")
        require(
            integer(cap.get("accept_index"), 1) and cap["accept_index"] == ordinal,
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
        require(integer(listener_port, 1, 65535), label + "invalid capability listener port")
        if listener is None:
            listener = listener_port
        require(listener_port == listener, label + "capability listener changed")
    return dict(valid=not reasons, reasons=reasons)
