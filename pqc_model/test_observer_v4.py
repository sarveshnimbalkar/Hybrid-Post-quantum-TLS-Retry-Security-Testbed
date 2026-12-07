"""Independent literal TLS fixtures: no production wire builders."""

import unittest

from . import observer_v4


def u16(n):
    return n.to_bytes(2, "big")


def ext(kind, data):
    return u16(kind) + u16(len(data)) + data


def frame(kind, body):
    message = bytes([kind]) + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x03" + u16(len(message)) + message


def client(groups=(4588, 29), shares=(4588,)):
    gs = b"".join(u16(g) for g in groups)
    ks = b"".join(u16(g) + u16(4) + b"abcd" for g in shares)
    extensions = ext(10, u16(len(gs)) + gs) + ext(51, u16(len(ks)) + ks)
    body = b"\x03\x03" + b"C" * 32 + b"\x00\x00\x02\x13\x01\x01\x00"
    return frame(1, body + u16(len(extensions)) + extensions)


def server(group=4588, hrr=False):
    random = (
        bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")
        if hrr
        else b"S" * 32
    )
    share = u16(group) if hrr else u16(group) + u16(4) + b"abcd"
    extensions = ext(43, b"\x03\x04") + ext(51, share)
    return frame(2, b"\x03\x03" + random + b"\x00\x13\x01\x00" + u16(len(extensions)) + extensions)


class ObserverTests(unittest.TestCase):
    def test_hrr_without_key_share_requires_a_well_formed_nonempty_cookie(self):
        for cookie in (b"", ext(44, u16(0)), ext(44, u16(2) + b"C")):
            with self.subTest(cookie=cookie):
                extensions = ext(43, b"\x03\x04") + cookie
                hrr = frame(
                    2,
                    b"\x03\x03"
                    + observer_v4.HRR_RANDOM
                    + b"\x00\x13\x01\x00"
                    + u16(len(extensions))
                    + extensions,
                )
                got = observer_v4.parse_connection(client() + client(), hrr + server())
                self.assertEqual(got["status"], "unknown")

    def test_cookie_only_hrr_does_not_require_a_requested_group(self):
        def hello(cookie=False):
            body = client()[9:]
            extensions = body[43:] + ext(43, b"\x02\x03\x04")
            if cookie:
                extensions += ext(44, u16(1) + b"C")
            return frame(1, body[:41] + u16(len(extensions)) + extensions)

        extensions = ext(43, b"\x03\x04") + ext(44, u16(1) + b"C")
        hrr = frame(
            2,
            b"\x03\x03"
            + observer_v4.HRR_RANDOM
            + b"\x00\x13\x01\x00"
            + u16(len(extensions))
            + extensions,
        )
        got = observer_v4.parse_connection(hello() + hello(True), hrr + server())
        self.assertEqual(got["status"], "observed")
        self.assertEqual(got["server_hellos"][0], dict(selected_group=None, hrr=True))
        self.assertEqual(got["selected_group"], 4588)
        # A cookie retry is not a substitute for final negotiation evidence.
        self.assertEqual(
            observer_v4.parse_connection(hello() + hello(True), hrr)["status"], "unknown"
        )

    def test_extracts_numeric_groups_from_real_hello_messages(self):
        got = observer_v4.parse_connection(client(), server())
        self.assertEqual(got["status"], "observed")
        self.assertEqual(
            got["client_hellos"], [{"supported_groups": [4588, 29], "key_share_groups": [4588]}]
        )
        self.assertEqual(got["selected_group"], 4588)
        self.assertFalse(got["hrr"])

    def test_preserves_second_client_hello_and_hrr_separately(self):
        for group, initial in ((4588, 29), (29, 4588)):
            with self.subTest(group=group):
                got = observer_v4.parse_connection(
                    client(shares=(initial,)) + client(shares=(group,)),
                    server(group, hrr=True) + server(group),
                )
                self.assertEqual(got["status"], "observed")
                self.assertEqual(
                    [x["key_share_groups"] for x in got["client_hellos"]], [[initial], [group]]
                )
                self.assertEqual(
                    got["server_hellos"],
                    [
                        {"selected_group": group, "hrr": True},
                        {"selected_group": group, "hrr": False},
                    ],
                )
                self.assertTrue(got["hrr"])

    def test_reassembles_handshake_fragmented_across_records(self):
        wire = client()[5:]
        split = b"".join(
            b"\x16\x03\x03" + u16(len(p)) + p for p in (wire[:2], wire[2:17], wire[17:])
        )
        got = observer_v4.parse_connection(split, server(29))
        self.assertEqual(got["status"], "observed")
        self.assertEqual(got["selected_group"], 29)

    def test_missing_truncated_and_malformed_remain_unknown(self):
        for ch, sh in [
            (b"", b""),
            (client()[:-1], server()),
            (client(), server()[:-1]),
            (client(), server(hrr=True)),
            (b"\x16\x03\x03\x00\x04\x01\x00\x00\x00", server()),
        ]:
            with self.subTest(ch=ch[:10], sh=sh[:10]):
                got = observer_v4.parse_connection(ch, sh)
                self.assertEqual(got["status"], "unknown")
                self.assertTrue(got["errors"])

    def test_bounded_input(self):
        got = observer_v4.parse_connection(b"x" * (2 * 1024 * 1024 + 1), server())
        self.assertEqual(got["status"], "unknown")
        self.assertTrue(got["errors"])

    def test_rejects_inconsistent_hello_and_extension_lengths(self):
        for offset in (43, 45, 48, 50, 54, 56, 64, 66, 70):
            damaged = bytearray(client())
            damaged[offset] ^= 1
            with self.subTest(offset=offset):
                self.assertEqual(
                    observer_v4.parse_connection(bytes(damaged), server())["status"], "unknown"
                )

    def test_two_client_hellos_without_hrr_are_ambiguous(self):
        self.assertEqual(
            observer_v4.parse_connection(client() + client(), server())["status"], "unknown"
        )


if __name__ == "__main__":
    unittest.main()
