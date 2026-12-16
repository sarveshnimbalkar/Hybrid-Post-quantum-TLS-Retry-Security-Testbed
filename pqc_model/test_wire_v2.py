import importlib.util
import socket
import threading
import unittest


def vec(b):
    return len(b).to_bytes(2, "big") + b


def record(b, kind=22):
    return bytes([kind, 3, 3]) + vec(b)


def hello(groups=(29, 4588), shares=(29,), duplicate=False):
    g = vec(b"".join(x.to_bytes(2, "big") for x in groups))
    s = vec(b"".join(x.to_bytes(2, "big") + vec(b"x") for x in shares))
    ext = b"\x00\x0a" + vec(g) + b"\x00\x33" + vec(s)
    if duplicate:
        ext += b"\x00\x0a" + vec(g)
    body = b"\x03\x03" + b"\0" * 32 + b"\0" + vec(b"\x13\x01") + b"\x01\0" + vec(ext)
    return b"\x01" + len(body).to_bytes(3, "big") + body


class WireV2Tests(unittest.TestCase):
    def parser(self):
        from pqc_model.wire_v2 import ClientHelloObserver

        obs = {}
        return ClientHelloObserver(obs), obs

    def test_feature_exists(self):
        self.assertIsNotNone(
            importlib.util.find_spec("pqc_model.wire_v2"), "ClientHello capture module is missing"
        )

    def test_fragmented_records_and_second_hello(self):
        p, o = self.parser()
        h = hello()
        data = record(h[:9]) + record(h[9:]) + record(b"\x01", 20) + record(hello(shares=(4588,)))
        for b in data:
            p.feed(bytes([b]))
        p.finish()
        self.assertEqual(
            o["client_hellos"],
            [
                {"supported_groups": [29, 4588], "key_share_groups": [29]},
                {"supported_groups": [29, 4588], "key_share_groups": [4588]},
            ],
        )
        self.assertEqual(o["clienthello_errors"], [])

    def test_duplicate_extension_fail_closed(self):
        p, o = self.parser()
        p.feed(record(hello(duplicate=True)))
        p.feed(record(hello()))
        p.finish()
        self.assertEqual(o["client_hellos"], [])
        self.assertTrue(o["clienthello_errors"])

    def test_oversized_record_and_handshake(self):
        for data in [b"\x16\x03\x03\xff\xff", record(b"\x01\x01\x00\x01")]:
            p, o = self.parser()
            p.feed(data)
            self.assertTrue(o["clienthello_errors"])
            self.assertLessEqual(len(p.records) + len(p.handshakes), 65540)

    def test_eof_empty_and_partial(self):
        p, o = self.parser()
        p.finish()
        self.assertEqual(o["clienthello_errors"], [])
        p, o = self.parser()
        p.feed(record(hello())[:-1])
        p.finish()
        self.assertTrue(o["clienthello_errors"])

    def test_malformed_vector_and_third_hello(self):
        p, o = self.parser()
        p.feed(record(hello(groups=())))
        self.assertTrue(o["clienthello_errors"])
        self.assertEqual(o["client_hellos"], [])
        p, o = self.parser()
        p.feed(record(hello()) * 3)
        self.assertEqual(len(o["client_hellos"]), 2)
        self.assertTrue(o["clienthello_errors"])

    def test_reset_captures_received_but_withholds_clienthello(self):
        from pqc_model.wire_v2 import V2Relay

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        received = []

        def upstream():
            conn, _ = listener.accept()
            conn.settimeout(2)
            with conn:
                try:
                    received.append(conn.recv(4096))
                except ConnectionResetError:
                    received.append(b"")

        worker = threading.Thread(target=upstream)
        worker.start()
        relay = V2Relay(listener.getsockname()[1], attempt_id="probe:1", fault_spec="R").start()
        try:
            with socket.create_connection(("127.0.0.1", relay.port), timeout=2) as client:
                client.sendall(record(hello()))
                # Keep explicit cleanup exception handling for capture lifecycle readability.
                try:  # noqa: SIM105
                    client.recv(1)
                except ConnectionResetError:
                    pass
            worker.join(2)
        finally:
            relay.close()
            listener.close()
        self.assertEqual(received, [b""])
        self.assertTrue(relay.fault_journal["trigger_seen"])
        self.assertEqual(relay.observations[0]["client_hellos"][0]["supported_groups"], [29, 4588])
        self.assertEqual(relay.observations[0]["clienthello_errors"], [])

    def test_transparent_loopback(self):
        from pqc_model.wire_v2 import V2Relay

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        received = []
        payload = record(hello())

        def upstream():
            conn, _ = listener.accept()
            with conn:
                data = b""
                while len(data) < len(payload):
                    data += conn.recv(4096)
                received.append(data)
                conn.sendall(b"\x15\x03\x03\x00\x02\x02\x28")

        worker = threading.Thread(target=upstream)
        worker.start()
        relay = V2Relay(listener.getsockname()[1]).start()
        try:
            with socket.create_connection(("127.0.0.1", relay.port), timeout=2) as client:
                client.sendall(payload)
                self.assertEqual(client.recv(20), b"\x15\x03\x03\x00\x02\x02\x28")
                client.shutdown(socket.SHUT_WR)
            worker.join(2)
        finally:
            relay.close()
            listener.close()
        self.assertEqual(received, [payload])
        self.assertEqual(relay.observations[0]["client_hellos"][0]["key_share_groups"], [29])


if __name__ == "__main__":
    unittest.main()
