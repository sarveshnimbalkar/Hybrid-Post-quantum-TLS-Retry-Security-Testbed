import unittest

from .prior_art_v4 import derived_pcap, recover_derived_pcap


class DerivedEncapsulationTests(unittest.TestCase):
    def test_exact_stream_roundtrip_across_packet_splits(self):
        streams = (bytes(range(256)) * 600, b"\0\xff\x16\x03\x03" * 17000)
        self.assertEqual(recover_derived_pcap(derived_pcap(*streams)), streams)

    def test_absent_server_is_preserved(self):
        self.assertEqual(recover_derived_pcap(derived_pcap(b"client", b"")), (b"client", b""))

    def test_corrupt_payload_rejected(self):
        raw = bytearray(derived_pcap(b"actual TLS bytes", b""))
        raw[-1] ^= 1
        with self.assertRaisesRegex(ValueError, "corrupt"):
            recover_derived_pcap(raw)

    def test_truncated_capture_rejected(self):
        with self.assertRaisesRegex(ValueError, "truncated"):
            recover_derived_pcap(derived_pcap(b"client", b"server")[:-1])


if __name__ == "__main__":
    unittest.main()
