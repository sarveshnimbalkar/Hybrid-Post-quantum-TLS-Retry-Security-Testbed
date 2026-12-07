import socket
import threading
import unittest
from pqc_wire import ServerHelloObserver, WireRelay, HRR_RANDOM


def hello(group=0x11ec, hrr=False):
    share = group.to_bytes(2, 'big') + (b'' if hrr else b'\x00\x02xx')
    extensions = b'\x00\x2b\x00\x02\x03\x04' + b'\x00\x33' + len(share).to_bytes(2, 'big') + share
    body = b'\x03\x03' + (HRR_RANDOM if hrr else b'R'*32) + b'\x00\x13\x02\x00' + len(extensions).to_bytes(2, 'big') + extensions
    return b'\x02' + len(body).to_bytes(3, 'big') + body


def record(payload, kind=22):
    return bytes([kind, 3, 3]) + len(payload).to_bytes(2, 'big') + payload


def observation():
    return dict(group=None, group_id=None, serverhello_seen=False, hrr=False, errors=[])


class ParserTests(unittest.TestCase):
    def test_bytewise_fragmentation(self):
        result = observation()
        parser = ServerHelloObserver(result)
        message = hello()
        data = record(message[:7]) + record(message[7:])
        for value in data:
            parser.feed(bytes([value]))
        parser.finish()
        self.assertEqual(result['group'], 'X25519MLKEM768')
        self.assertFalse(result['errors'])

    def test_hrr_then_final(self):
        result = observation()
        parser = ServerHelloObserver(result)
        parser.feed(record(hello(hrr=True)))
        self.assertTrue(result['hrr'])
        self.assertFalse(result['serverhello_seen'])
        self.assertIsNone(result['group'])
        parser.feed(record(b'\x01', 20) + record(hello(0x1d)))
        parser.finish()
        self.assertEqual(result['group'], 'X25519')
        self.assertFalse(result['errors'])

    def test_truncation(self):
        for data in [record(hello())[:-1], record(hello()[:-1]), b'\x16\x03']:
            result = observation()
            parser = ServerHelloObserver(result)
            parser.feed(data)
            parser.finish()
            self.assertTrue(result['errors'])
            self.assertFalse(result['serverhello_seen'])

    def test_malformed_length(self):
        result = observation()
        parser = ServerHelloObserver(result)
        data = bytearray(hello())
        data[-4:-2] = b'\xff\xff'
        parser.feed(record(data))
        self.assertTrue(result['errors'])

    def test_alert(self):
        result = observation()
        parser = ServerHelloObserver(result)
        parser.feed(record(b'\x02\x28', 21))
        parser.finish()
        self.assertTrue(result['alert_before_serverhello'])
        self.assertFalse(result['errors'])

    def test_relay_transparency_and_port_mapping(self):
        upstream = socket.socket()
        upstream.bind(('127.0.0.1', 0))
        upstream.listen()
        upstream.settimeout(2)
        received = []
        errors = []
        def serve():
            try:
                conn, peer = upstream.accept()
                with conn:
                    conn.settimeout(2)
                    received.append((conn.recv(4), peer[1]))
                    conn.sendall(record(hello()))
            except Exception as exc:
                errors.append(exc)
        thread = threading.Thread(target=serve)
        thread.start()
        relay = WireRelay(upstream.getsockname()[1]).start()
        try:
            with socket.create_connection(('127.0.0.1', relay.port), timeout=2) as client:
                client.sendall(b'ping')
                got = bytearray()
                while True:
                    part = client.recv(1024)
                    if not part:
                        break
                    got.extend(part)
                self.assertEqual(bytes(got), record(hello()))
        finally:
            self.assertTrue(relay.close())
            upstream.close()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertFalse(errors)
        self.assertEqual(received[0][0], b'ping')
        self.assertEqual(relay.observations[0]['upstream_local_port'], received[0][1])
        self.assertEqual(relay.observations[0]['group'], 'X25519MLKEM768')

    def test_close_idle_connection_is_bounded(self):
        upstream = socket.socket()
        upstream.bind(('127.0.0.1', 0))
        upstream.listen()
        upstream.settimeout(2)
        relay = WireRelay(upstream.getsockname()[1]).start()
        client = socket.create_connection(('127.0.0.1', relay.port), timeout=2)
        server = None
        try:
            server, _ = upstream.accept()
            self.assertTrue(relay.close(timeout=2))
            self.assertTrue(relay.observations[0]['relay_closed'])
        finally:
            client.close()
            if server:
                server.close()
            upstream.close()
            relay.close()


if __name__ == '__main__':
    unittest.main()
