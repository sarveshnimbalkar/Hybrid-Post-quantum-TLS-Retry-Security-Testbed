"""Bounded TLS traces retain received bytes, including withheld fault bytes."""

import base64
import importlib
import unittest


class CaptureV4Tests(unittest.TestCase):
    def test_direction_bytes_are_retained_separately(self):
        m = importlib.import_module("pqc_model.capture_v4")
        relay = m.TraceRelay(4433)
        obs = {
            "connection_id": 1,
            "group_id": None,
            "serverhello_seen": False,
            "errors": [],
            "relay_closed": True,
        }
        client = b"\x15\x03\x03\x00\x02\x02\x28"
        server = b"\x15\x03\x03\x00\x02\x02\x28"
        relay._observe_client(client, obs)
        relay._observe_server(server, obs)
        relay._finish_client(obs)
        self.assertEqual(base64.b64decode(obs["wire_trace"]["client_b64"]), client)
        self.assertEqual(base64.b64decode(obs["wire_trace"]["server_b64"]), server)
        self.assertEqual(obs["wire_trace"]["errors"], [])

    def test_capture_overflow_is_bounded_and_visible(self):
        m = importlib.import_module("pqc_model.capture_v4")
        relay = m.TraceRelay(4433)
        obs = {"connection_id": 1, "errors": []}
        relay._observe_server(b"x" * (m.TRACE_LIMIT + 1), obs)
        relay._finish_client(obs)
        self.assertEqual(len(base64.b64decode(obs["wire_trace"]["server_b64"])), m.TRACE_LIMIT)
        self.assertTrue(obs["wire_trace"]["errors"])

    def test_trace_buffers_are_connection_local(self):
        m = importlib.import_module("pqc_model.capture_v4")
        relay = m.TraceRelay(4433)
        a = {"connection_id": 1, "errors": []}
        b = {"connection_id": 2, "errors": []}
        relay._observe_server(b"a", a)
        relay._observe_server(b"b", b)
        relay._finish_client(a)
        relay._finish_client(b)
        self.assertEqual(base64.b64decode(a["wire_trace"]["server_b64"]), b"a")
        self.assertEqual(base64.b64decode(b["wire_trace"]["server_b64"]), b"b")
