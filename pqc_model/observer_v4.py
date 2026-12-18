"""Offline Scapy observer; deliberately independent of project wire parsers.

Only TLS record and handshake framing is handled here. Scapy decodes all
hello fields and extensions. This reports observations, never policy PASS.
"""

import struct
import sys
from pathlib import Path
from typing import Any, TypedDict

MAX_DIRECTION_BYTES = 2 * 1024 * 1024
MAX_RECORD_BYTES = 18432
HRR_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")


class ParsedConnection(TypedDict):
    observer: str
    status: str
    client_hellos: list[dict[str, list[int]]]
    server_hellos: list[dict[str, int | bool | None]]
    hrr: bool
    selected_group: int | None
    errors: list[str]


def _scapy() -> tuple[Any, Any, Any, Any, Any, Any]:
    # Prefer the repository-local pin unless Scapy is already imported. Always
    # check the loaded version; an arbitrary environment is not silently trusted.
    local = Path(__file__).resolve().parents[1] / "artifacts" / "python-v4"
    if local.is_dir() and str(local) not in sys.path:
        sys.path.insert(0, str(local))
    import scapy

    if scapy.__version__ != "2.6.1":
        raise ImportError("observer requires Scapy 2.6.1")
    from scapy.layers.tls.extensions import TLS_Ext_SupportedGroups
    from scapy.layers.tls.handshake import TLS13ClientHello, TLS13ServerHello
    from scapy.layers.tls.keyexchange_tls13 import (
        TLS_Ext_KeyShare_CH,
        TLS_Ext_KeyShare_HRR,
        TLS_Ext_KeyShare_SH,
    )

    return (
        TLS13ClientHello,
        TLS13ServerHello,
        TLS_Ext_SupportedGroups,
        TLS_Ext_KeyShare_CH,
        TLS_Ext_KeyShare_SH,
        TLS_Ext_KeyShare_HRR,
    )


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def _messages(data: object) -> list[bytes]:  # noqa: C901
    if not isinstance(data, bytes) or len(data) > MAX_DIRECTION_BYTES:
        raise ValueError("invalid or oversized direction capture")
    pending = bytearray()
    offset = 0
    messages = []
    while offset < len(data):
        if len(data) - offset < 5:
            raise ValueError("incomplete TLS record header")
        kind = data[offset]
        version = data[offset + 1 : offset + 3]
        size = int.from_bytes(data[offset + 3 : offset + 5], "big")
        if version not in (b"\x03\x01", b"\x03\x02", b"\x03\x03") or size > MAX_RECORD_BYTES:
            raise ValueError("invalid TLS record framing")
        offset += 5
        if size > len(data) - offset:
            raise ValueError("incomplete TLS record payload")
        payload = data[offset : offset + size]
        offset += size
        if kind == 22:
            pending.extend(payload)
            while len(pending) >= 4:
                length = int.from_bytes(pending[1:4], "big") + 4
                if length > MAX_DIRECTION_BYTES:
                    raise ValueError("oversized TLS handshake")
                if len(pending) < length:
                    break
                messages.append(bytes(pending[:length]))
                del pending[:length]
        elif kind not in (20, 21, 23):
            raise ValueError("unexpected TLS record type")
        elif pending:
            raise ValueError("interleaved incomplete TLS handshake")
    if pending:
        raise ValueError("incomplete TLS handshake")
    return messages


def _extensions(packet: Any, message: bytes) -> list[Any]:
    """Reject Scapy's permissive partial decoding before reporting evidence."""
    extensions: list[Any] = packet.ext
    if extensions is None or packet.extlen is None:
        raise ValueError("missing hello extensions")
    if packet.msglen != len(message) - 4 or packet.sidlen != len(packet.sid):
        raise ValueError("inconsistent hello length")
    if sum(4 + int(e.len) for e in extensions) != packet.extlen:
        raise ValueError("inconsistent extension vector")
    if len(bytes(packet)) != len(message) or len(packet.payload):
        raise ValueError("unparsed hello bytes")
    seen = set()
    for extension in extensions:
        if extension.type in seen or len(bytes(extension)) != extension.len + 4:
            raise ValueError("duplicate or truncated extension")
        seen.add(extension.type)
    return extensions


def _valid_share(share: Any) -> int:
    if (
        share is None
        or share.kxlen is None
        or share.kxlen != len(share.key_exchange)
        or not share.kxlen
    ):
        raise ValueError("truncated or empty key share")
    return int(share.group)


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def parse_connection(client_bytes: bytes, server_bytes: bytes) -> ParsedConnection:  # noqa: C901
    """Observe two ordered, reassembled TCP direction byte streams.

    ``observed`` means complete parseable CH and final SH evidence, not TLS
    authentication, policy compliance, or successful application delivery.
    """
    result: ParsedConnection = {
        "observer": "scapy-2.6.1",
        "status": "unknown",
        "client_hellos": [],
        "server_hellos": [],
        "hrr": False,
        "selected_group": None,
        "errors": [],
    }
    try:
        CH, SH, Groups, ShareCH, ShareSH, ShareHRR = _scapy()
        for message in _messages(client_bytes):
            if message[0] != 1:
                continue
            packet = CH(message)
            groups = None
            shares = None
            for extension in _extensions(packet, message):
                if isinstance(extension, Groups):
                    groups = [int(g) for g in extension.groups]
                    if (
                        extension.groupslen != len(groups) * 2
                        or extension.len != extension.groupslen + 2
                    ):
                        raise ValueError("inconsistent supported groups")
                elif isinstance(extension, ShareCH):
                    shares = [_valid_share(s) for s in extension.client_shares]
                    size = sum(4 + s.kxlen for s in extension.client_shares)
                    if size != extension.client_shares_len or extension.len != size + 2:
                        raise ValueError("inconsistent client key shares")
            if groups is None or shares is None:
                raise ValueError("missing supported groups or client key share")
            result["client_hellos"].append({"supported_groups": groups, "key_share_groups": shares})
        for message in _messages(server_bytes):
            if message[0] != 2:
                continue
            packet = SH(message)
            hrr = packet.random_bytes == HRR_RANDOM
            selected = None
            cookie = False
            for extension in _extensions(packet, message):
                if hrr and isinstance(extension, ShareHRR):
                    if extension.len != 2:
                        raise ValueError("invalid HRR selected group")
                    selected = int(extension.selected_group)
                elif not hrr and isinstance(extension, ShareSH):
                    selected = _valid_share(extension.server_share)
                    if extension.len != 4 + extension.server_share.kxlen:
                        raise ValueError("inconsistent server key share")
                elif hrr and extension.type == 44:
                    size = len(extension.cookie)
                    if not size or extension.cookielen != size or extension.len != size + 2:
                        raise ValueError("invalid HRR cookie")
                    cookie = True
            # HRR may request only a cookie, without selecting a new group.
            # Final ServerHello must still supply the negotiated key share.
            if selected is None and (not hrr or not cookie):
                raise ValueError("missing server selected group")
            result["server_hellos"].append({"selected_group": selected, "hrr": hrr})
            result["hrr"] |= hrr
            if not hrr:
                result["selected_group"] = selected
        if not result["client_hellos"] or result["selected_group"] is None:
            raise ValueError("missing ClientHello or final ServerHello")
        if len(result["client_hellos"]) > 2 or len(result["server_hellos"]) > 2:
            raise ValueError("unexpected hello count")
        if not result["hrr"] and (
            len(result["client_hellos"]) != 1 or len(result["server_hellos"]) != 1
        ):
            raise ValueError("ambiguous hello sequence without HRR")
        if result["hrr"] and (
            len(result["client_hellos"]) != 2
            or [x["hrr"] for x in result["server_hellos"]] != [True, False]
        ):
            raise ValueError("incomplete HRR exchange")
        result["status"] = "observed"
    except (
        ImportError,
        ValueError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        struct.error,
    ) as exc:
        result["errors"].append(f"{type(exc).__name__}: {exc}")
    return result
