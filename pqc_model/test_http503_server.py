"""Both handlers must honor the explicitly configured HTTP control status."""

import tempfile
import unittest
from pathlib import Path

from .client import _transfer
from .demo import make_certificates
from .operation import Operation
from .tls_server import LocalTLSServer
from .toolchain import CURL, OPENSSL


class HTTP503ServerTests(unittest.TestCase):
    def test_both_handlers_emit_configured_503_after_receiving_the_request(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            setup = root / "setup"
            setup.mkdir()
            ca, cert, key = make_certificates(OPENSSL, setup)
            for capture in (False, True):
                with self.subTest(capture_plaintext=capture):
                    operation = Operation.create()
                    output = root / str(capture)
                    output.mkdir()
                    server = LocalTLSServer(
                        cert, key, operation, capture_plaintext=capture, response_status=503
                    ).start()
                    try:
                        result = _transfer(
                            CURL,
                            server.server_port,
                            ca,
                            operation,
                            output,
                            "localhost",
                            "X25519MLKEM768",
                        )
                    finally:
                        self.assertTrue(server.close())
                    self.assertEqual(result["metadata"]["http_code"], 503)
                    self.assertEqual(result["response"], operation.acknowledgement)
