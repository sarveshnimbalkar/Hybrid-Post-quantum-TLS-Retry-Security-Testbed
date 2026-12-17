"""The refusal monitor must observe actual loopback connects and close cleanly."""

import socket
import unittest
from unittest.mock import patch

from scripts.guard_control import ConnectionTrap


class GuardControlTests(unittest.TestCase):
    def test_zero_connections_only_complete_after_monitor_closes(self):
        with ConnectionTrap() as trap:
            self.assertFalse(trap.snapshot()["complete"])
        self.assertTrue(trap.snapshot()["complete"])
        self.assertEqual(trap.snapshot()["accepted_tcp_connections"], 0)
        self.assertFalse(trap.thread.is_alive())

    def test_connections_cannot_disappear_during_shutdown(self):
        with ConnectionTrap() as trap:
            for _ in range(3):
                with socket.create_connection(("127.0.0.1", trap.port), timeout=1):
                    pass
        self.assertTrue(trap.snapshot()["complete"])
        self.assertEqual(trap.snapshot()["accepted_tcp_connections"], 3)

    def test_exception_still_closes_socket_and_worker(self):
        with self.assertRaisesRegex(ValueError, "stop"), ConnectionTrap() as trap:
            raise ValueError("stop")
        self.assertTrue(trap.snapshot()["complete"])
        self.assertFalse(trap.thread.is_alive())
        self.assertEqual(trap.listener.fileno(), -1)

    def test_interrupted_join_still_closes_listener_and_reaps_worker(self):
        trap = ConnectionTrap().__enter__()
        original = trap.thread.join
        count = 0

        def join(timeout):
            nonlocal count
            count += 1
            if count == 1:
                raise KeyboardInterrupt
            return original(timeout)

        with (
            patch.object(trap.thread, "join", side_effect=join),
            self.assertRaises(KeyboardInterrupt),
        ):
            trap.__exit__(None, None, None)
        self.assertEqual(trap.listener.fileno(), -1)
        self.assertFalse(trap.thread.is_alive())
        self.assertFalse(trap.snapshot()["complete"])


if __name__ == "__main__":
    unittest.main()
