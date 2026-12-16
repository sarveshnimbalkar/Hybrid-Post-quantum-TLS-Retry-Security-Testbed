"""Constructor ownership regression: post-bind setup failure closes listener."""

import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pqc_model.demo import make_certificates
from pqc_model.operation import Operation
from pqc_model.runtime_v2 import Phase2TLSServer
from pqc_model.tls_server import LocalTLSServer
from pqc_model.toolchain import OPENSSL


class RuntimeV2CleanupTests(unittest.TestCase):
    def test_second_context_failure_closes_partial_server_listener(self):
        captured = []
        base_init = LocalTLSServer.__init__
        load_chain = ssl.SSLContext.load_cert_chain
        calls = 0

        def capture(server, *args, **kwargs):
            base_init(server, *args, **kwargs)
            captured.append(server)

        def fail_second(context, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ssl.SSLError("seeded second-context configuration failure")
            return load_chain(context, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            _, cert, key = make_certificates(OPENSSL, Path(directory))
            try:
                # Keep explicit nested scopes for fixture and patch lifetimes.
                with (  # noqa: SIM117
                    patch.object(LocalTLSServer, "__init__", capture),
                    patch.object(ssl.SSLContext, "load_cert_chain", fail_second),
                ):
                    with self.assertRaisesRegex(ssl.SSLError, "seeded second-context"):
                        Phase2TLSServer(
                            cert,
                            key,
                            Operation.create(),
                            cap_profile="stable-both",
                            after_connections=1,
                        )
                self.assertEqual(len(captured), 1)
                self.assertIsNone(captured[0].worker.ident)
                self.assertEqual(
                    captured[0].socket.fileno(),
                    -1,
                    "constructor must close its bound listener before reraising",
                )
            finally:
                for server in captured:
                    server.close()


if __name__ == "__main__":
    unittest.main()
