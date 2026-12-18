"""Opt-in relay-received raw TLS traces; no packet driver or firewall changes.

Both observers receive these same bytes, including bytes a fault later withholds.
This is a relay capture boundary, not proof that bytes reached the other peer.
"""

import base64
from typing import Any, Literal, TypedDict

from .runtime_v3 import SequenceRelay
from .wire_v2 import V2Relay


class _Trace(TypedDict):
    client: bytearray
    server: bytearray
    errors: list[str]


class _CompletedTrace(TypedDict):
    client: bytes | bytearray
    server: bytes | bytearray
    errors: list[str]


TRACE_LIMIT = 1024 * 1024


class TraceRelay(V2Relay):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._traces: dict[int, _Trace] = {}

    def _record(
        self, data: bytes, observation: dict[str, Any], direction: Literal["client", "server"]
    ) -> None:
        trace = self._traces.setdefault(
            observation["connection_id"], dict(client=bytearray(), server=bytearray(), errors=[])
        )
        room = TRACE_LIMIT - len(trace[direction])
        trace[direction].extend(data[:room])
        if len(data) > room and direction + " trace limit exceeded" not in trace["errors"]:
            trace["errors"].append(direction + " trace limit exceeded")

    def _observe_client(self, data: bytes, observation: dict[str, Any]) -> None:
        self._record(data, observation, "client")
        super()._observe_client(data, observation)

    def _observe_server(self, data: bytes, observation: dict[str, Any]) -> None:
        self._record(data, observation, "server")

    def _finish_client(self, observation: dict[str, Any]) -> None:
        super()._finish_client(observation)
        empty: _CompletedTrace = dict(client=b"", server=b"", errors=[])
        trace = self._traces.pop(observation["connection_id"], empty)
        observation["wire_trace"] = dict(
            client_b64=base64.b64encode(trace["client"]).decode(),
            server_b64=base64.b64encode(trace["server"]).decode(),
            errors=trace["errors"],
            boundary="relay_received_before_fault_forwarding",
        )


class TraceSequenceRelay(SequenceRelay):
    worker_factory = TraceRelay
