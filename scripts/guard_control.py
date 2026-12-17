"""Separate loopback listener control; never fabricates a TLS evidence verdict."""

import socket
import threading
import time
from pathlib import Path

from pqc_model.evaluate_v3 import write_json
from pqc_model.runtime_v3 import _client_input, _invoke_client
from scripts.diagnose_java import invocation_summary


class ConnectionTrap:
    def __init__(self):
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.errors = []
        self.accepts = 0
        self.closed = self.forced = False
        self.started_ns = self.finished_ns = None
        self.listener = None
        self.thread = None

    def _watch(self):
        self.ready.set()
        while True:
            try:
                connection, _ = self.listener.accept()
                with connection:
                    self.accepts += 1
            except TimeoutError:
                # Drain queued connects before accepting a quiet shutdown.
                if self.stop.is_set():
                    return
            except OSError as error:
                self.errors.append(repr(error))
                return

    def __enter__(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.listener.bind(("127.0.0.1", 0))
            self.port = self.listener.getsockname()[1]
            self.listener.listen(128)
            self.listener.settimeout(0.05)
            self.started_ns = time.monotonic_ns()
            self.thread = threading.Thread(target=self._watch, daemon=True)
            self.thread.start()
            if not self.ready.wait(1):
                raise RuntimeError("connection monitor failed to become ready")
        except BaseException:
            # Cleanup also covers interruption during listener/thread startup.
            self._close()
            raise
        return self

    def _close(self):
        self.stop.set()
        try:
            if self.thread is not None and self.thread.ident is not None:
                self.thread.join(1)
        finally:
            if self.listener is not None:
                self.listener.close()
            if self.thread is not None and self.thread.is_alive():
                self.forced = True
                self.thread.join(1)
            self.closed = True
            self.finished_ns = time.monotonic_ns()

    def __exit__(self, kind, error, traceback):
        self._close()
        return False

    def snapshot(self):
        alive = self.thread is not None and self.thread.is_alive()
        return dict(
            schema="loopback-guard-control/v1",
            accepted_tcp_connections=self.accepts,
            complete=self.closed
            and self.ready.is_set()
            and not alive
            and not self.forced
            and not self.errors,
            errors=list(self.errors),
            started_ns=self.started_ns,
            finished_ns=self.finished_ns,
            scope="Listener active across client process; no TLS classification performed",
        )


def measure(client, operation, output):
    output.mkdir(parents=True, exist_ok=False)
    with ConnectionTrap() as trap:
        command, data = _client_input(
            client, trap, Path(output / "unused-ca.pem"), operation, output
        )
        raw = _invoke_client(command, data)
    control = trap.snapshot()
    control["client_interval_within_monitor"] = (
        control["started_ns"] <= raw["started_ns"] <= raw["finished_ns"] <= control["finished_ns"]
    )
    write_json(output / "client.raw.json", raw)
    write_json(output / "guard-control.json", control)
    return dict(guard_control=control, invocation=invocation_summary(raw))
