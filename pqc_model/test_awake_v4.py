"""Prevent only automatic system idle sleep, without changing power plans."""

import importlib
import unittest
from unittest.mock import Mock, patch


class AwakeV4Tests(unittest.TestCase):
    def test_request_is_restored_even_when_measurement_raises(self):
        m = importlib.import_module("pqc_model.awake_v4")
        api = Mock(return_value=1)
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with patch.object(m, "_windows_api", return_value=api), patch.object(m, "_WINDOWS", True):  # noqa: SIM117
            with self.assertRaisesRegex(RuntimeError, "measurement"):
                with m.keep_awake():
                    raise RuntimeError("measurement")
        self.assertEqual([c.args[0] for c in api.call_args_list], [0x80000001, 0x80000000])

    def test_failed_request_stops_before_measurement(self):
        m = importlib.import_module("pqc_model.awake_v4")
        api = Mock(return_value=0)
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with patch.object(m, "_windows_api", return_value=api), patch.object(m, "_WINDOWS", True):  # noqa: SIM117
            with self.assertRaises(OSError):
                with m.keep_awake():
                    self.fail("measurement started without requested idle-sleep protection")

    def test_non_windows_does_not_call_windows_api(self):
        m = importlib.import_module("pqc_model.awake_v4")
        with patch.object(m, "_windows_api") as api, patch.object(m, "_WINDOWS", False):
            with m.keep_awake():
                pass
            api.assert_not_called()
