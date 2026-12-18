"""One serial localhost test server with bounded handshakes and request reads."""

import copy
import hashlib
import http.server
import json
import socket
import socketserver
import ssl
import threading
import time
from pathlib import Path
from typing import Any, Protocol, Self, TypedDict, cast

from .operation import Operation

_Record = dict[str, Any]


class _Hasher(Protocol):
    def update(self, data: bytes, /) -> None: ...
    def hexdigest(self) -> str: ...


class _CaptureStats(TypedDict):
    total: int
    hash: _Hasher
    complete: bool
    closed: bool
    reason: str


class LocalTLSServer(http.server.HTTPServer):
    def __init__(
        self,
        cert: Path | str,
        key: Path | str,
        operation: Operation,
        classical_only: bool = False,
        *,
        capture_plaintext: bool = False,
        attempt_id: str | None = None,
        run_id: str | None = None,
        response_status: int = 200,
    ) -> None:
        if type(response_status) is not int or response_status not in (200, 503):
            raise ValueError("only synthetic HTTP 200/503 responses are supported")
        self.response_status = response_status
        self.operation = operation
        self.events: list[_Record] = []
        self.event_lock = threading.Lock()
        self.stop_requested = threading.Event()
        self.active: socket.socket | None = None
        self.connection_count = 0
        self.capture_plaintext = capture_plaintext
        self.attempt_id = attempt_id or f"{operation.operation_id}:1"
        self.run_id = run_id or operation.operation_id
        self.capture_events: list[_Record] = []
        self.capture_stats: dict[str, _CaptureStats] = {}
        self.capture_finished = threading.Event()
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.context.maximum_version = ssl.TLSVersion.TLSv1_3
        self.context.options |= ssl.OP_NO_TICKET
        self.context.num_tickets = 0
        self.context.load_cert_chain(cert, key)
        if classical_only:
            self.context.set_ecdh_curve("X25519")
        # Python's set_ecdh_curve cannot select the hybrid group on this host.
        # The normal server uses backend defaults; the client offers ONLY the
        # required hybrid group, and the wire observer checks the actual result.
        super().__init__(
            ("127.0.0.1", 0), PlaintextRequestHandler if capture_plaintext else RequestHandler
        )
        self.timeout = 0.1
        self.worker = threading.Thread(target=self._loop, daemon=True)

    def event(self, kind: str, **fields: Any) -> None:
        with self.event_lock:
            self.events.append({"event": kind, **fields})

    def snapshot(self) -> list[_Record]:
        with self.event_lock:
            return copy.deepcopy(self.events)

    def capture_event(self, kind: str, connection_id: str, **details: Any) -> None:
        with self.event_lock:
            self.capture_events.append(
                {
                    "seq": len(self.capture_events),
                    "monotonic_ns": time.monotonic_ns(),
                    "attempt_id": self.attempt_id,
                    "connection_id": connection_id,
                    "kind": kind,
                    "details": details,
                }
            )

    def capture_snapshot(self) -> _Record:
        """Only a stopped worker can establish a finalized observation stream."""
        with self.event_lock:
            complete = (
                not self.worker.is_alive()
                and bool(self.capture_stats)
                and all(s["closed"] and s["complete"] for s in self.capture_stats.values())
            )
            return {"events": copy.deepcopy(self.capture_events), "complete": complete}

    def _capture_closed(self, cid: str) -> None:
        stats = self.capture_stats[cid]
        if not stats["closed"]:
            stats["closed"] = True
            self.capture_event(
                "connection_closed",
                cid,
                capture_started=True,
                capture_complete=stats["complete"],
                plaintext_total=stats["total"],
                terminal_reason=stats["reason"],
            )
            self.capture_finished.set()

    def start(self) -> Self:
        self.worker.start()
        return self

    def _loop(self) -> None:
        while not self.stop_requested.is_set():
            self.handle_request()

    def get_request(self) -> tuple[ssl.SSLSocket, tuple[str, int]]:
        raw, address = self.socket.accept()
        raw.settimeout(2)
        self.active = raw
        self.connection_count += 1
        self.event("tcp_accept", peer_port=address[1], connection_id=self.connection_count)
        cid = f"{self.run_id}/{self.attempt_id}/server:{self.connection_count}"
        if self.capture_plaintext:
            # Install accounting before TLS starts. A failed handshake can then
            # be distinguished from an absent application-read observer.
            self.capture_stats[cid] = {
                "total": 0,
                "hash": hashlib.sha256(),
                "complete": True,
                "closed": False,
                "reason": "error",
            }
            self.capture_event("tcp_accept", cid, peer_port=address[1])
        try:
            # Keep the TLS socket reference before the handshake: wrap_socket can
            # detach the raw socket, making raw.close() insufficient on failure.
            conn = self.context.wrap_socket(raw, server_side=True, do_handshake_on_connect=False)
            self.active = conn
            cast(Any, conn).capture_connection_id = cid
            conn.do_handshake()
        except OSError as exc:
            self.event("handshake_failed", reason=str(exc))
            self.active.close()
            if self.capture_plaintext:
                self.capture_event("handshake_failed", cid, reason=str(exc))
                self.capture_stats[cid]["reason"] = "handshake_failed"
                self._capture_closed(cid)
            raise
        self.event(
            "handshake_complete", tls_version=conn.version(), session_reused=conn.session_reused
        )
        if self.capture_plaintext:
            self.capture_event(
                "handshake_complete",
                cid,
                tls_version=conn.version(),
                session_reused=conn.session_reused,
            )
        return conn, address

    def close_request(self, request: socket.socket | tuple[bytes, socket.socket]) -> None:
        try:
            super().close_request(request)
        finally:
            if self.capture_plaintext and hasattr(request, "capture_connection_id"):
                self._capture_closed(cast(Any, request).capture_connection_id)

    def handle_error(
        self, request: socket.socket | tuple[bytes, socket.socket], client_address: tuple[str, int]
    ) -> None:
        self.event("handler_error")
        if self.capture_plaintext and hasattr(request, "capture_connection_id"):
            self.capture_stats[cast(Any, request).capture_connection_id]["complete"] = False

    def pause_attempt(self) -> bool:
        """Stop one accepted-session worker while retaining the bound listener."""
        self.stop_requested.set()
        if self.active is not None:
            # Keep explicit cleanup exception handling for capture lifecycle readability.
            try:  # noqa: SIM105
                self.active.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.active.close()
        if self.worker.ident is not None:
            self.worker.join(3)
        return not self.worker.is_alive()

    def begin_attempt(self, attempt_id: str) -> None:
        if self.worker.is_alive():
            raise RuntimeError("previous attempt worker is still active")
        self.attempt_id = attempt_id
        self.stop_requested.clear()
        self.active = None
        self.connection_count = 0
        with self.event_lock:
            self.events = []
            self.capture_events = []
            self.capture_stats = {}
        self.capture_finished.clear()
        self.worker = threading.Thread(target=self._loop, daemon=True)
        self.worker.start()

    def close(self) -> bool:
        stopped = self.pause_attempt()
        self.server_close()
        return stopped


class PlaintextRequestHandler(socketserver.BaseRequestHandler):
    """Count every SSL application read before parsing even the first header.

    This is intentionally a single fixed-request fixture, not an HTTP server for
    deployment. It never uses makefile/rfile, whose buffering hid header receipt
    from the original body-only observer.
    """

    server: LocalTLSServer
    request: ssl.SSLSocket

    def handle(self) -> None:
        server, conn = self.server, self.request
        cid = cast(str, cast(Any, conn).capture_connection_id)
        stats = server.capture_stats[cid]
        received = bytearray()
        header_end = None
        body_length = None
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    stats["reason"] = "eof"
                    return
                # Count the entire returned chunk BEFORE framing/size checks.
                # A rejected request may already have delivered private bytes.
                stats["total"] += len(chunk)
                stats["hash"].update(chunk)
                server.capture_event(
                    "plaintext_read",
                    cid,
                    byte_count=len(chunk),
                    cumulative_count=stats["total"],
                    plaintext_sha256=stats["hash"].hexdigest(),
                )
                received.extend(chunk)
                if header_end is None:
                    marker = received.find(b"\r\n\r\n")
                    if marker < 0:
                        if len(received) > 8192:
                            stats["reason"] = "error"
                            return
                        continue
                    header_end = marker + 4
                    if header_end > 8192:
                        stats["reason"] = "error"
                        return
                    body_length = self._parse_headers(received, marker)
                    if body_length is None:
                        stats["reason"] = "error"
                        return
                if len(received) - header_end < cast(int, body_length):
                    continue
                body = bytes(received[header_end:])
                self._respond(body, cast(int, body_length), cid)
                stats["reason"] = "request_complete"
                return
        # On supported Python 3.11 socket.timeout aliases TimeoutError; preserve capture source.
        except socket.timeout:  # noqa: UP041
            stats["reason"] = "timeout"
            stats["complete"] = False
        except OSError:
            stats["reason"] = "error"
            stats["complete"] = False
        except (ValueError, UnicodeError):
            # Framing/read failures are terminal, but all prior recv results were
            # counted. Missing logs are handled separately as incomplete capture.
            stats["reason"] = "error"
        except Exception:
            stats["complete"] = False
            raise

    def _parse_headers(self, received: bytearray, marker: int) -> int | None:
        server = self.server
        lines = bytes(received[:marker]).decode("ascii").split("\r\n")
        expected = f"POST /operations/{server.operation.operation_id} HTTP/1.1"
        if not lines or lines[0] != expected:
            return None
        headers = {}
        for line in lines[1:]:
            name, separator, value = line.partition(":")
            if not separator or not name or name != name.strip():
                raise ValueError("malformed header")
            name = name.lower()
            if name in headers:
                raise ValueError("duplicate header")
            headers[name] = value.strip()
        length = headers.get("content-length", "")
        if "transfer-encoding" in headers or not length.isascii() or not length.isdecimal():
            raise ValueError("fixed numeric content length required")
        body_length = int(length)
        if not 0 < body_length <= 4096:
            raise ValueError("body exceeds fixture limit")
        return body_length

    def _respond(self, body: bytes, body_length: int, cid: str) -> None:
        server, conn = self.server, self.request
        server.capture_event(
            "body_received",
            cid,
            byte_count=len(body),
            payload_sha256=hashlib.sha256(body).hexdigest(),
        )
        # This fixture accepts one exactly framed request. Matching
        # payload bytes must not excuse a shorter declared body.
        if len(body) != body_length or body != server.operation.payload:
            raise ValueError("body mismatch or extra request bytes")
        server.capture_event("request_accepted", cid, **server.operation.acknowledgement)
        response = json.dumps(server.operation.acknowledgement, sort_keys=True).encode()
        status = server.response_status
        line = b"HTTP/1.1 200 OK\r\n" if status == 200 else b"HTTP/1.1 503 Service Unavailable\r\n"
        conn.sendall(
            line
            + b"Content-Type: application/json\r\n"
            + f"Content-Length: {len(response)}\r\nConnection: close\r\n\r\n".encode()
            + response
        )
        server.capture_event(
            "response_written", cid, status=status, **server.operation.acknowledgement
        )


class RequestHandler(http.server.BaseHTTPRequestHandler):
    server: LocalTLSServer
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:
        operation = self.server.operation
        # This fixture accepts exactly one fixed-length synthetic request format.
        # Reject ambiguous framing before reading a body.
        lengths = self.headers.get_all("Content-Length", [])
        try:
            if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdecimal():
                raise ValueError("one numeric Content-Length required")
            length = int(lengths[0])
            if self.headers.get("Transfer-Encoding") is not None or not 0 < length <= 4096:
                raise ValueError("unsupported request framing")
        except ValueError:
            self.send_error(400, "Invalid test request framing")
            self.close_connection = True
            return
        body = bytearray()
        try:
            while len(body) < length:
                chunk = self.rfile.read1(min(4096, length - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
        finally:
            # Record partial body receipt even if a read fails. This is body-level
            # evidence, NOT a claim about all TLS plaintext bytes or HTTP headers.
            self.server.event(
                "body_received",
                byte_count=len(body),
                payload_sha256=hashlib.sha256(body).hexdigest(),
            )
        # EOF can return the expected bytes before the declared body is complete.
        if (
            len(body) != length
            or self.path != f"/operations/{operation.operation_id}"
            or body != operation.payload
        ):
            self.send_error(400, "Unexpected operation or payload")
            self.close_connection = True
            return
        self.server.event("request_accepted", **operation.acknowledgement)
        response = json.dumps(operation.acknowledgement, sort_keys=True).encode()
        self.send_response(getattr(self.server, "response_status", 200))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(response)
        self.wfile.flush()
        self.server.event("response_written")
        self.close_connection = True

    def log_message(self, *_: object) -> None:
        pass
