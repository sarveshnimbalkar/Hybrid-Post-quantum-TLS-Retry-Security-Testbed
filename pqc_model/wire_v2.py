"""Bounded ClientHello diagnostics at the client-facing relay receive boundary.

These bytes may subsequently be withheld by an R fault. They prove receipt by
this relay, not forwarding to the server. V1 normalized observations omit them.
"""

from typing import Any

from .fault_proxy import FaultRelay

_Record = dict[str, Any]


class _Cursor:
    def __init__(self, data: bytes) -> None:
        self.data, self.pos = data, 0

    def take(self, count: int) -> bytes:
        if self.pos + count > len(self.data):
            raise ValueError("truncated ClientHello vector")
        value = self.data[self.pos : self.pos + count]
        self.pos += count
        return value

    def vector(self, width: int = 2) -> bytes:
        return self.take(int.from_bytes(self.take(width), "big"))

    def end(self) -> None:
        if self.pos != len(self.data):
            raise ValueError("ClientHello vector has trailing bytes")


class ClientHelloObserver:
    def __init__(self, observation: _Record) -> None:
        self.observation = observation
        observation.setdefault("client_hellos", [])
        observation.setdefault("clienthello_errors", [])
        self.records, self.handshakes = bytearray(), bytearray()
        self.failed = self.done = False

    def error(self, reason: str) -> None:
        self.observation["clienthello_errors"].append(reason)
        self.failed = True
        self.records.clear()
        self.handshakes.clear()

    def feed(self, data: bytes) -> None:
        # Bound transient storage even if a caller supplies arbitrarily large data.
        for offset in range(0, len(data), 4096):
            if self.failed or self.done:
                return
            self.records.extend(data[offset : offset + 4096])
            while len(self.records) >= 5:
                kind = self.records[0]
                length = int.from_bytes(self.records[3:5], "big")
                if length > 18432:
                    self.error("client TLS record exceeds observer limit")
                    return
                if len(self.records) < length + 5:
                    break
                payload = bytes(self.records[5 : length + 5])
                del self.records[: length + 5]
                if kind == 22:
                    self.handshakes.extend(payload)
                    self._messages()
                elif kind in (21, 23):
                    if self.handshakes:
                        self.error("client handshake interrupted by non-handshake record")
                    else:
                        self.done = True
                        self.records.clear()
                elif kind != 20 or payload != b"\x01":
                    self.error("unexpected client TLS record")
                if self.failed or self.done:
                    return

    def _messages(self) -> None:
        while len(self.handshakes) >= 4:
            kind = self.handshakes[0]
            length = int.from_bytes(self.handshakes[1:4], "big")
            if length > 65536:
                self.error("client handshake exceeds observer limit")
                return
            if kind != 1:
                self.error("unexpected plaintext client handshake")
                return
            if len(self.handshakes) < length + 4:
                return
            body = bytes(self.handshakes[4 : length + 4])
            del self.handshakes[: length + 4]
            try:
                if len(self.observation["client_hellos"]) >= 2:
                    raise ValueError("more than two ClientHellos")
                parsed = self._hello(body)
            except ValueError as exc:
                self.error(str(exc))
                return
            self.observation["client_hellos"].append(parsed)

    @staticmethod
    def _hello(body: bytes) -> dict[str, list[int]]:
        c = _Cursor(body)
        if c.take(2) != b"\x03\x03":
            raise ValueError("unexpected ClientHello legacy version")
        c.take(32)
        if len(c.vector(1)) > 32:
            raise ValueError("ClientHello session ID too long")
        suites = c.vector()
        if not suites or len(suites) % 2:
            raise ValueError("invalid ClientHello cipher suites")
        if c.vector(1) != b"\x00":
            raise ValueError("invalid ClientHello compression")
        e = _Cursor(c.vector())
        c.end()
        extensions = {}
        while e.pos < len(e.data):
            kind = int.from_bytes(e.take(2), "big")
            value = e.vector()
            if kind in extensions:
                raise ValueError("duplicate ClientHello extension")
            extensions[kind] = value
        if 10 not in extensions or 51 not in extensions:
            raise ValueError("missing ClientHello supported_groups or key_share")
        g = _Cursor(extensions[10])
        raw = g.vector()
        g.end()
        if not raw or len(raw) % 2:
            raise ValueError("invalid ClientHello supported_groups")
        groups = [int.from_bytes(raw[i : i + 2], "big") for i in range(0, len(raw), 2)]
        s = _Cursor(extensions[51])
        shares = _Cursor(s.vector())
        s.end()
        ids = []
        while shares.pos < len(shares.data):
            group = int.from_bytes(shares.take(2), "big")
            if not shares.vector() or group not in groups or group in ids:
                raise ValueError("invalid ClientHello key_share")
            ids.append(group)
        if len(set(groups)) != len(groups):
            raise ValueError("duplicate ClientHello supported group")
        return {"supported_groups": groups, "key_share_groups": ids}

    def finish(self) -> None:
        if not self.failed and not self.done and (self.records or self.handshakes):
            self.error("truncated client TLS record or handshake at EOF")


class V2Relay(FaultRelay):
    """FaultRelay plus observational ClientHello capture; no byte rewriting."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._client_observers: dict[int, ClientHelloObserver] = {}

    def _client_observer(self, observation: _Record) -> ClientHelloObserver:
        key = observation["connection_id"]
        if key not in self._client_observers:
            self._client_observers[key] = ClientHelloObserver(observation)
        return self._client_observers[key]

    def _observe_client(self, data: bytes, observation: _Record) -> None:
        self._client_observer(observation).feed(data)

    def _finish_client(self, observation: _Record) -> None:
        self._client_observer(observation).finish()
        self._client_observers.pop(observation["connection_id"], None)
