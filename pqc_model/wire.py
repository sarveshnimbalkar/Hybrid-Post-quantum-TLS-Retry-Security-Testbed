"""Bounded localhost byte relay; observes plaintext TLS ServerHello, never terminates TLS.

Observation is not proof of handshake authentication or application delivery. TLS 1.3
resumption cannot be excluded by this observer alone. Fresh connections are a caller
requirement. Later encrypted handshake records are deliberately not decoded.
"""

import select
import socket
import threading
import time
from collections.abc import Callable
from typing import Any, Self, cast

_Record = dict[str, Any]

HRR_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")
GROUPS = {0x11EC: "X25519MLKEM768", 0x001D: "X25519"}


class ServerHelloObserver:
    """Incremental record + handshake parser with strict lengths and bounded buffers."""

    def __init__(self, observation: _Record) -> None:
        self.observation = observation
        self.records = bytearray()
        self.handshakes = bytearray()
        self.done = False
        self.failed = False

    def error(self, message: str) -> None:
        self.observation["errors"].append(message)
        self.failed = True

    def feed(self, data: bytes) -> None:
        if self.done or self.failed:
            return
        self.records.extend(data)
        while len(self.records) >= 5 and not (self.done or self.failed):
            kind = self.records[0]
            length = int.from_bytes(self.records[3:5], "big")
            if length > 18432:
                self.error("TLS record exceeds observer limit")
                return
            if len(self.records) < 5 + length:
                return
            payload = bytes(self.records[5 : 5 + length])
            del self.records[: 5 + length]
            if kind == 22:
                self.handshakes.extend(payload)
                self._messages()
            elif kind == 21:
                self.observation["alert_before_serverhello"] = True
                self.done = True
            elif kind == 23:
                self.error("encrypted record before observed ServerHello")
            elif kind != 20:
                self.error("unexpected TLS record type before ServerHello")

    def _messages(self) -> None:
        while len(self.handshakes) >= 4 and not (self.done or self.failed):
            kind = self.handshakes[0]
            length = int.from_bytes(self.handshakes[1:4], "big")
            if length > 65536:
                self.error("handshake exceeds observer limit")
                return
            if len(self.handshakes) < length + 4:
                return
            body = bytes(self.handshakes[4 : 4 + length])
            del self.handshakes[: 4 + length]
            if kind != 2:
                self.error("unexpected server handshake before ServerHello")
                return
            try:
                self._serverhello(body)
            except ValueError as exc:
                self.error(str(exc))

    def _serverhello(self, body: bytes) -> None:
        def require(condition: bool, message: str) -> None:
            if not condition:
                raise ValueError(message)

        require(len(body) >= 38, "truncated ServerHello fixed fields")
        require(body[:2] == b"\x03\x03", "unexpected ServerHello legacy version")
        sid_len = body[34]
        pos = 35 + sid_len
        require(sid_len <= 32 and len(body) >= pos + 5, "invalid ServerHello session ID/fields")
        require(body[pos + 2] == 0, "invalid ServerHello compression")
        size = int.from_bytes(body[pos + 3 : pos + 5], "big")
        pos += 5
        require(pos + size == len(body), "invalid ServerHello extensions length")
        extensions = {}
        while pos < len(body):
            require(pos + 4 <= len(body), "truncated ServerHello extension header")
            kind = int.from_bytes(body[pos : pos + 2], "big")
            size = int.from_bytes(body[pos + 2 : pos + 4], "big")
            pos += 4
            require(pos + size <= len(body), "truncated ServerHello extension")
            require(kind not in extensions, "duplicate ServerHello extension")
            extensions[kind] = body[pos : pos + size]
            pos += size
        require(extensions.get(43) == b"\x03\x04", "ServerHello is not observed TLS 1.3")
        key_share = extensions.get(51)
        hrr = body[2:34] == HRR_RANDOM
        if hrr:
            require(key_share is None or len(key_share) == 2, "invalid HRR key_share")
            self.observation["hrr"] = True
            self.observation["hrr_requested_group_id"] = (
                int.from_bytes(key_share, "big") if key_share else None
            )
            # Continue: a subsequent full ServerHello is a separate handshake message.
            return
        require(
            key_share is not None and len(key_share) >= 4, "missing fresh ServerHello key_share"
        )
        key_share = cast(bytes, key_share)
        group_id = int.from_bytes(key_share[:2], "big")
        share_len = int.from_bytes(key_share[2:4], "big")
        require(
            share_len > 0 and share_len + 4 == len(key_share),
            "invalid ServerHello key_share length",
        )
        self.observation.update(
            serverhello_seen=True,
            group_id=group_id,
            group=GROUPS.get(group_id, f"0x{group_id:04x}"),
        )
        self.done = True

    def finish(self) -> None:
        if not self.done and not self.failed:
            if self.records or self.handshakes:
                self.error("truncated TLS record or handshake at EOF")
            elif self.observation["hrr"]:
                self.error("EOF after HRR without final ServerHello")
            else:
                self.observation["closed_without_serverhello"] = True


class WireRelay:
    def __init__(
        self, upstream_port: int, on_event: Callable[[_Record], object] | None = None
    ) -> None:
        self.upstream_port = upstream_port
        self.on_event = on_event
        self.observations: list[_Record] = []
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.sockets: set[socket.socket] = set()
        self.workers: list[threading.Thread] = []
        self.listener: socket.socket | None = None
        self.thread: threading.Thread | None = None
        self.port: int | None = None

    def _event(self, observation: _Record) -> None:
        if self.on_event:
            try:
                self.on_event(dict(observation))
            except Exception as exc:
                observation["errors"].append(f"event callback failed: {exc!r}")

    def start(self) -> Self:
        if self.listener is not None:
            raise RuntimeError("relay already started")
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(16)
        self.listener.settimeout(0.1)
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self._accept, daemon=True)
        self.thread.start()
        return self

    def _accept(self) -> None:
        while not self.stop.is_set():
            try:
                client, _ = cast(socket.socket, self.listener).accept()
            # On supported Python 3.11 socket.timeout aliases TimeoutError; preserve capture source.
            except socket.timeout:  # noqa: UP041
                continue
            except OSError:
                break
            with self.lock:
                self.sockets.add(client)
                observation: _Record = {
                    "connection_id": len(self.observations) + 1,
                    "group": None,
                    "group_id": None,
                    "serverhello_seen": False,
                    "hrr": False,
                    "errors": [],
                    "upstream_local_port": None,
                }
                self.observations.append(observation)
                worker = threading.Thread(
                    target=self._forward, args=(client, observation), daemon=True
                )
                self.workers.append(worker)
            worker.start()

    def _observe_client(self, data: bytes, observation: _Record) -> None:
        """Optional diagnostic hook before forwarding client bytes."""

    def _observe_server(self, data: bytes, observation: _Record) -> None:
        """Optional diagnostic hook for relay-received server bytes."""

    def _finish_client(self, observation: _Record) -> None:
        """Optional diagnostic hook when a connection terminates."""

    def _forward(self, client: socket.socket, observation: _Record) -> None:
        upstream = socket.socket()
        observer = ServerHelloObserver(observation)
        with self.lock:
            self.sockets.add(upstream)
        try:
            upstream.settimeout(2)
            upstream.connect(("127.0.0.1", self.upstream_port))
            observation["upstream_local_port"] = upstream.getsockname()[1]
            client.settimeout(1)
            upstream.settimeout(1)
            active = {client, upstream}
            while active and not self.stop.is_set():
                ready, _, _ = select.select(list(active), [], [], 0.1)
                for source in ready:
                    target = upstream if source is client else client
                    data = source.recv(65536)
                    if not data:
                        active.remove(source)
                        if source is upstream:
                            observer.finish()
                        # Keep explicit cleanup exception handling for capture lifecycle readability.
                        try:  # noqa: SIM105
                            target.shutdown(socket.SHUT_WR)
                        except OSError:
                            pass
                        continue
                    if source is client:
                        self._observe_client(data, observation)
                    if source is upstream:
                        self._observe_server(data, observation)
                        observer.feed(data)
                    target.sendall(data)
        except (OSError, ValueError) as exc:
            if not self.stop.is_set():
                observation["errors"].append(f"relay I/O failed: {exc!r}")
        finally:
            self._finish_client(observation)
            observer.finish()
            for conn in (client, upstream):
                # Keep explicit cleanup exception handling for capture lifecycle readability.
                try:  # noqa: SIM105
                    conn.close()
                except OSError:
                    pass
                with self.lock:
                    self.sockets.discard(conn)
            observation["relay_closed"] = True
            self._event(observation)

    def close(self, timeout: float = 3) -> bool:
        deadline = time.monotonic() + max(0, timeout)
        self.stop.set()
        if self.listener is not None:
            self.listener.close()
        with self.lock:
            sockets = list(self.sockets)
        for conn in sockets:
            # Keep explicit cleanup exception handling for capture lifecycle readability.
            try:  # noqa: SIM105
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()
        # Thread.start() can fail after the listening socket was allocated.
        # Closing that socket is still required, but joining an unstarted thread
        # raises RuntimeError and would interrupt the rest of cleanup.
        if self.thread and self.thread.ident is not None:
            self.thread.join(max(0, deadline - time.monotonic()))
        for worker in self.workers:
            if worker.ident is not None:
                worker.join(max(0, deadline - time.monotonic()))
        return (not self.thread or not self.thread.is_alive()) and all(
            not w.is_alive() for w in self.workers
        )
