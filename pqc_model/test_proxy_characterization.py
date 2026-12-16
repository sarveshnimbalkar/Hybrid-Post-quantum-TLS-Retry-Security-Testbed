"""Offline differential observations for the fault relay."""

import importlib.util
from pathlib import Path
from unittest import TestCase, mock

from . import fault_proxy


def original():
    path = Path(__file__).parents[1] / "docs/working-model-2026-12-16/proxy/fault_proxy.original.py"
    spec = importlib.util.spec_from_file_location("pqc_model._original_proxy", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def observe(module, token, scenario):
    calls = []
    client = mock.Mock(name="client")
    upstream = mock.Mock(name="upstream")
    for name, conn in [("client", client), ("upstream", upstream)]:
        for method in ("settimeout", "connect", "shutdown", "sendall", "close", "setsockopt"):
            getattr(conn, method).side_effect = lambda *args, n=name, m=method: calls.append(
                (n, m, args)
            )
    upstream.getsockname.return_value = ("localhost", 12)
    client.recv.return_value = b"" if scenario == "eof" else b"client"
    upstream.recv.return_value = b"" if scenario == "eof" else b"server"
    if scenario == "reset_failure":
        upstream.setsockopt.side_effect = OSError("linger")
    observation = {"connection_id": 3, "errors": []}
    with (
        mock.patch.object(module.socket, "socket", return_value=upstream),
        mock.patch.object(module.time, "monotonic_ns", return_value=99),
    ):
        relay = module.FaultRelay(42, fault_spec=token)
        relay._observe_client = lambda *a: calls.append(("observe_client",))
        relay._observe_server = lambda *a: calls.append(("observe_server",))
        relay._finish_client = lambda *a: calls.append(("finish_client",))
        relay._event = lambda *a: calls.append(("event",))
        observer = mock.Mock()
        observer.finish.side_effect = lambda: calls.append(("finish_observer",))
        observer.feed.side_effect = lambda data: calls.append(("observer_feed", data))
        gate = mock.Mock(observer=None, held_bytes=7)
        gate.feed.return_value = (b"prefix", scenario in ("reset", "drop", "reset_failure"))
        relay.stop.wait = lambda duration: calls.append(("wait", duration))
        ready = [[client, upstream], []]

        def select(*args):
            if scenario in ("oserror", "valueerror"):
                raise (OSError("io") if scenario == "oserror" else ValueError("value"))
            if ready:
                return ready.pop(0), [], []
            relay.stop.set()
            return [], [], []

        with (
            mock.patch.object(module._wire, "ServerHelloObserver", return_value=observer),
            mock.patch.object(module, "RecordGate", return_value=gate),
            mock.patch.object(module.select, "select", side_effect=select),
        ):
            relay._forward(client, observation)
        return calls, observation, relay.fault_journal, relay.reset_outcomes


class ProxyCharacterization(TestCase):
    def test_differential(self):
        baseline = original()
        for token in ("R", "D"):
            for scenario in (
                "eof",
                "pass",
                "reset",
                "drop",
                "reset_failure",
                "oserror",
                "valueerror",
            ):
                with self.subTest(token=token, scenario=scenario):
                    self.assertEqual(
                        observe(baseline, token, scenario), observe(fault_proxy, token, scenario)
                    )

    def test_no_fault_delegates(self):
        relay = fault_proxy.FaultRelay(42)
        with mock.patch.object(
            fault_proxy._wire.WireRelay, "_forward", return_value="delegated"
        ) as forward:
            self.assertEqual(relay._forward("client", "observation"), "delegated")
            forward.assert_called_once_with("client", "observation")
