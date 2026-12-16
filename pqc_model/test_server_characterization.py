"""Deterministic differential characterization of plaintext capture."""

import hashlib
import importlib.util
import ssl
import unittest
from pathlib import Path
from types import SimpleNamespace

from pqc_model.tls_server import PlaintextRequestHandler


def observe(handler, chunks, send_error=None, status=200):
    events, sent = [], []
    stats = dict(total=0, hash=hashlib.sha256(), complete=True, closed=False, reason="error")
    chunks = iter(chunks)

    def recv(size):
        if size != 4096:
            raise AssertionError(size)
        chunk = next(chunks, b"")
        if isinstance(chunk, Exception):
            raise chunk
        return chunk

    def sendall(data):
        sent.append(data)
        if send_error:
            raise send_error

    server = SimpleNamespace(
        capture_stats={"cid": stats},
        response_status=status,
        operation=SimpleNamespace(operation_id="op", payload=b"abc", acknowledgement={"ok": True}),
        capture_event=lambda *args, **kwargs: events.append((args, kwargs)),
    )
    conn = SimpleNamespace(capture_connection_id="cid", recv=recv, sendall=sendall)
    error = None
    try:
        handler(conn, None, server)
    except Exception as exc:
        error = (type(exc).__name__, str(exc))
    stats["hash"] = stats["hash"].hexdigest()
    return stats, events, sent, error


class ServerCharacterization(unittest.TestCase):
    def test_differential(self):
        path = (
            Path(__file__).parents[1]
            / "docs/working-model-2026-12-16/server/tls_server.original.py"
        )
        spec = importlib.util.spec_from_file_location("original_server", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        prefix = b"POST /operations/op HTTP/1.1\r\n"
        good = prefix + b"Content-Length: 3\r\n\r\nabc"
        cases = [
            [good[:10], good[10:-2], good[-2:]],
            [good],
            [b"x" * 8193],
            [prefix + b"x" * 8193 + b"\r\n\r\n"],
            [b"GET / HTTP/1.1\r\n\r\n"],
            [prefix + b"bad\r\n\r\n"],
            [prefix + b" X: a\r\n\r\n"],
            [prefix + b"X: a\r\nx: b\r\n\r\n"],
            [prefix + b"\xff\r\n\r\n"],
            [good + b"x"],
            [good[:-1] + b"d"],
            [good[:-1]],
            [],
            [TimeoutError("timeout")],
            [ssl.SSLError("ssl")],
            [OSError("io")],
            [RuntimeError("unexpected")],
        ]
        for length in (b"", b"-1", b"0", b"4097", b"no"):
            cases.append([prefix + b"Content-Length: " + length + b"\r\n\r\nabc"])
        cases.append([prefix + b"Content-Length: 3\r\nTransfer-Encoding: chunked\r\n\r\nabc"])
        for chunks in cases:
            with self.subTest(chunks=chunks):
                self.assertEqual(
                    observe(PlaintextRequestHandler, chunks),
                    observe(module.PlaintextRequestHandler, chunks),
                )
        for status in (200, 503):
            for error in (None, OSError("send"), RuntimeError("send")):
                self.assertEqual(
                    observe(PlaintextRequestHandler, [good], error, status),
                    observe(module.PlaintextRequestHandler, [good], error, status),
                )
