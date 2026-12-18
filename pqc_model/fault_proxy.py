"""Non-terminating, bounded TLS record fault relay for local experiments."""

from __future__ import annotations

import os
import select
import socket
import struct
import time
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, cast

from .fixtures_v1 import load_wire_module

if TYPE_CHECKING:
    from . import wire as _wire
else:
    _wire = load_wire_module()

_Record = dict[str, Any]


class RecordGate:
    """Hold complete containing records until a handshake decision is possible."""

    def __init__(self, token: str, observation: _Record) -> None:
        self.token = token
        self.observation = observation
        self.records = bytearray()
        self.span = bytearray()
        self.handshakes = bytearray()
        self.triggered = False
        # Scenario tokens describe synthetic faults, not credentials.
        self.observer = _wire.ServerHelloObserver(observation) if token == "D" else None  # noqa: S105

    def feed(self, data: bytes) -> tuple[bytes, bool]:
        self.records.extend(data)
        output = bytearray()
        while len(self.records) >= 5:
            size = int.from_bytes(self.records[3:5], "big")
            if size > 18432:
                raise ValueError("TLS record exceeds observer limit")
            if len(self.records) < size + 5:
                break
            record = bytes(self.records[: size + 5])
            del self.records[: size + 5]
            self.span.extend(record)
            if len(self.span) > 131072:
                raise ValueError("held record span exceeds fault buffer limit")
            if self.observer:
                self.observer.feed(record)
                if self.observer.failed:
                    raise ValueError("invalid ServerHello while selecting fault")
                self.triggered = self.observation["serverhello_seen"]
                incomplete = bool(self.observer.handshakes)
            else:
                if record[0] == 22:
                    self.handshakes.extend(record[5:])
                while len(self.handshakes) >= 4:
                    length = int.from_bytes(self.handshakes[1:4], "big")
                    if length > 65536:
                        raise ValueError("handshake exceeds observer limit")
                    if len(self.handshakes) < length + 4:
                        break
                    kind = self.handshakes[0]
                    del self.handshakes[: length + 4]
                    if kind == 1:
                        self.triggered = True
                        break
                incomplete = bool(self.handshakes)
            if self.triggered:
                return bytes(output), True
            if not incomplete:
                output.extend(self.span)
                self.span.clear()
        return bytes(output), False

    @property
    def held_bytes(self) -> int:
        return len(self.span) + len(self.records)


class FaultRelay(_wire.WireRelay):
    def __init__(
        self,
        upstream_port: int,
        attempt_id: str | None = None,
        fault_spec: str | None = None,
        on_event: Callable[[_Record], object] | None = None,
    ) -> None:
        super().__init__(upstream_port, on_event)
        if fault_spec not in (None, "R", "D"):
            raise ValueError("fault_spec must be R, D or None")
        self.attempt_id = attempt_id
        self.fault_spec = fault_spec
        self.fault_journal: _Record | None = (
            None
            if fault_spec is None
            else {
                "attempt_id": attempt_id,
                "connection_id": None,
                "token": fault_spec,
                "direction": "client_to_server" if fault_spec == "R" else "server_to_client",
                "trigger_index": 1,
                "trigger_seen": False,
                "action_applied": False,
                "held_bytes": 0,
                "forwarded_trigger_bytes": 0,
                "monotonic_ns": time.monotonic_ns(),
                "error": None,
            }
        )
        self.reset_outcomes: list[_Record] = []

    def _abort(self, connections: Sequence[socket.socket]) -> bool:
        successful = True
        for conn in connections:
            result: _Record = {
                "side": "client" if conn is connections[0] else "upstream",
                "linger_set": False,
                "close_returned": False,
                "error": None,
            }
            try:
                # Winsock uses two unsigned shorts; POSIX uses two ints.
                linger = struct.pack("HH" if os.name == "nt" else "ii", 1, 0)
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
                result["linger_set"] = True
                conn.close()
                result["close_returned"] = True
            except OSError as exc:
                result["error"] = repr(exc)
                successful = False
            self.reset_outcomes.append(result)
        return successful

    def _apply_fault(
        self,
        client: socket.socket,
        upstream: socket.socket,
        observation: _Record,
        gate: RecordGate,
        journal: _Record,
    ) -> None:
        journal.update(
            connection_id=observation["connection_id"],
            trigger_seen=True,
            held_bytes=gate.held_bytes,
            monotonic_ns=time.monotonic_ns(),
        )
        if self.fault_spec == "R":
            journal["action_applied"] = self._abort((client, upstream))
            if not journal["action_applied"]:
                journal["error"] = "unsupported or failed abortive close; see reset_outcomes"
        else:
            journal["action_applied"] = True
            # No traffic in either direction is released after this point.
            self.stop.wait(3)

    def _forward_data(
        self,
        source: socket.socket,
        target: socket.socket,
        data: bytes,
        client: socket.socket,
        upstream: socket.socket,
        observation: _Record,
        observer: _wire.ServerHelloObserver,
        gate: RecordGate,
        journal: _Record,
    ) -> bool:
        if source is client:
            self._observe_client(data, observation)
        if source is upstream:
            self._observe_server(data, observation)
        selected = (source is client) == (self.fault_spec == "R")
        if source is upstream and self.fault_spec != "D":
            observer.feed(data)
        if selected and not journal["trigger_seen"]:
            data, triggered = gate.feed(data)
            if data:
                target.sendall(data)
            if not triggered:
                return False
            self._apply_fault(client, upstream, observation, gate, journal)
            return True
        target.sendall(data)
        return False

    def _forward(self, client: socket.socket, observation: _Record) -> None:
        if self.fault_spec is None:
            return super()._forward(client, observation)
        upstream = socket.socket()
        observer = _wire.ServerHelloObserver(observation)
        gate = RecordGate(self.fault_spec, observation)
        journal = cast(_Record, self.fault_journal)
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
                        # Keep explicit cleanup exception handling for capture lifecycle readability.
                        try:  # noqa: SIM105
                            target.shutdown(socket.SHUT_WR)
                        except OSError:
                            pass
                        continue
                    if self._forward_data(
                        source, target, data, client, upstream, observation, observer, gate, journal
                    ):
                        return
        except (OSError, ValueError) as exc:
            observation["errors"].append(f"relay I/O failed: {exc!r}")
            if journal["error"] is None:
                journal["error"] = repr(exc)
        finally:
            self._finish_client(observation)
            (gate.observer or observer).finish()
            for conn in (client, upstream):
                conn.close()
                with self.lock:
                    self.sockets.discard(conn)
            observation["relay_closed"] = True
            self._event(observation)
