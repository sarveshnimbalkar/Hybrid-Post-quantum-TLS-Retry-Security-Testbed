import socket
import time
import unittest

from .fault_proxy import FaultRelay, RecordGate, _wire


def record(payload, kind=22):
    return bytes([kind, 3, 3]) + len(payload).to_bytes(2, "big") + payload


def hello(hrr=False):
    share = b"\x00\x1d" + (b"" if hrr else b"\x00\x02xx")
    ext = b"\x00\x2b\x00\x02\x03\x04\x00\x33" + len(share).to_bytes(2, "big") + share
    body = (
        b"\x03\x03"
        + (_wire.HRR_RANDOM if hrr else b"R" * 32)
        + b"\x00\x13\x02\x00"
        + len(ext).to_bytes(2, "big")
        + ext
    )
    return b"\x02" + len(body).to_bytes(3, "big") + body


def observation():
    return dict(group=None, group_id=None, serverhello_seen=False, hrr=False, errors=[])


class FaultTests(unittest.TestCase):
    def test_clienthello_all_fragment_prefixes_held(self):
        message = b"\x01\x00\x00\x08abcdefgh"
        data = record(message[:2]) + record(message[2:7]) + record(message[7:])
        gate = RecordGate("R", observation())
        for value in data[:-1]:
            output, triggered = gate.feed(bytes([value]))
            self.assertEqual(output, b"")
            self.assertFalse(triggered)
        self.assertEqual(gate.feed(data[-1:]), (b"", True))
        self.assertEqual(gate.held_bytes, len(data))

    def test_hrr_forwarded_final_span_held(self):
        obs = observation()
        gate = RecordGate("D", obs)
        hrr = record(hello(True))
        self.assertEqual(gate.feed(hrr), (hrr, False))
        self.assertTrue(obs["hrr"])
        final = hello()
        span = record(final[:8]) + record(final[8:])
        self.assertEqual(gate.feed(span[:-1]), (b"", False))
        self.assertEqual(gate.feed(span[-1:]), (b"", True))
        self.assertTrue(obs["serverhello_seen"])
        self.assertEqual(gate.held_bytes, len(span))

    def test_lengths_bounded(self):
        with self.assertRaises(ValueError):
            RecordGate("R", observation()).feed(b"\x16\x03\x03\xff\xff")
        with self.assertRaises(ValueError):
            RecordGate("R", observation()).feed(record(b"\x01\x01\x00\x01"))

    def test_live_abortive_close_and_zero_upstream_trigger(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(2)
        relay = FaultRelay(listener.getsockname()[1], "test:1", "R").start()
        client = socket.create_connection(("127.0.0.1", relay.port), timeout=2)
        upstream, _ = listener.accept()
        upstream.settimeout(2)
        try:
            client.sendall(record(b"\x01\x00\x00\x04test"))
            for conn in (client, upstream):
                with self.assertRaises(ConnectionResetError):
                    conn.recv(1)
            self.assertTrue(relay.close())
            self.assertTrue(relay.fault_journal["action_applied"])
            self.assertEqual(relay.fault_journal["forwarded_trigger_bytes"], 0)
            self.assertTrue(
                all(r["linger_set"] and r["close_returned"] for r in relay.reset_outcomes)
            )
            self.assertTrue(relay.observations[0]["relay_closed"])
        finally:
            client.close()
            upstream.close()
            listener.close()
            relay.close()

    def test_live_drop_holds_final_and_closes(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(2)
        relay = FaultRelay(listener.getsockname()[1], "test:1", "D").start()
        client = socket.create_connection(("127.0.0.1", relay.port), timeout=2)
        upstream, _ = listener.accept()
        try:
            upstream.sendall(record(hello(True)))
            self.assertEqual(client.recv(4096), record(hello(True)))
            upstream.sendall(record(hello()))
            client.settimeout(0.2)
            with self.assertRaises(socket.timeout):
                client.recv(1)
            self.assertTrue(relay.fault_journal["trigger_seen"])
            client.settimeout(4)
            started = time.monotonic()
            self.assertEqual(client.recv(1), b"")
            self.assertGreater(time.monotonic() - started, 2)
            self.assertTrue(relay.close())
            self.assertTrue(relay.observations[0]["relay_closed"])
        finally:
            client.close()
            upstream.close()
            listener.close()
            relay.close()

    def test_no_fault_is_transparent(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        relay = FaultRelay(listener.getsockname()[1]).start()
        client = socket.create_connection(("127.0.0.1", relay.port), timeout=2)
        upstream, _ = listener.accept()
        upstream.settimeout(2)
        try:
            client.sendall(b"transparent")
            self.assertEqual(upstream.recv(100), b"transparent")
            upstream.sendall(record(hello()))
            self.assertEqual(client.recv(1000), record(hello()))
            self.assertIsNone(relay.fault_journal)
        finally:
            client.close()
            upstream.close()
            listener.close()
            self.assertTrue(relay.close())


if __name__ == "__main__":
    unittest.main()
