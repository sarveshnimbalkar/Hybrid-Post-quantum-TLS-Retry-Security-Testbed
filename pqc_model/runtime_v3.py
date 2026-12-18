"""One client invocation, multiple TCP sessions, one original operation policy.

No predictions are imported. Faults attach to actual accepted relay sessions,
not to wrapper loop iterations or client-reported attempt numbers.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import socket
import ssl
import subprocess
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, cast

from .clients_v3 import curl_command
from .demo import make_certificates, write_json
from .fixtures_v1 import _environment
from .operation import Operation
from .runtime_v2 import Phase2TLSServer
from .toolchain import CURL as CURL
from .toolchain import OPENSSL as OPENSSL
from .wire_v2 import V2Relay

_Record = dict[str, Any]


class _ClientRelay(Protocol):
    @property
    def port(self) -> int | None: ...


def event_for(script: object, ordinal: object) -> str:
    if (
        type(script) is not list
        or not 1 <= len(script) <= 3
        or any(e not in ("S", "R", "D", "5") for e in script)
        or type(ordinal) is not int
        or ordinal < 1
    ):
        raise ValueError("invalid connection script or ordinal")
    return cast(str, script[ordinal - 1]) if ordinal <= len(script) else "S"


class SequenceServer(Phase2TLSServer):
    def __init__(self, *args: Any, script: list[str], **kwargs: Any) -> None:
        event_for(script, 1)
        self.script = list(script)
        super().__init__(*args, **kwargs)

    def get_request(self) -> tuple[ssl.SSLSocket, tuple[str, int]]:
        self.response_status = 503 if event_for(self.script, self.total_accepts + 1) == "5" else 200
        return super().get_request()


class SequenceRelay(V2Relay):
    worker_factory: Callable[..., V2Relay] | None = None

    def __init__(self, upstream_port: int, script: list[str], attempt_id: str) -> None:
        event_for(script, 1)
        self.script, self.attempt_id = list(script), attempt_id
        super().__init__(upstream_port, attempt_id=attempt_id)

    def _forward(self, client: socket.socket, observation: _Record) -> None:
        token = event_for(self.script, observation["connection_id"])
        # Each worker owns its gate and journal. Sharing a single FaultRelay
        # journal across automatic retries would overwrite the first session.
        factory = V2Relay if self.worker_factory is None else self.worker_factory
        worker = factory(
            self.upstream_port,
            attempt_id=self.attempt_id,
            fault_spec=token if token in ("R", "D") else None,
        )
        worker.lock, worker.sockets, worker.stop = self.lock, self.sockets, self.stop
        try:
            worker._forward(client, observation)
        finally:
            observation["script_event"] = token
            observation["fault"] = copy.deepcopy(worker.fault_journal)
            observation["reset_outcomes"] = copy.deepcopy(worker.reset_outcomes)


def curl_config(command: Sequence[str]) -> str:
    """Serialize controlled argv through stdin, avoiding Windows/MSYS quoting."""
    flags = {
        "silent",
        "show-error",
        "verbose",
        "http1.1",
        "tlsv1.3",
        "no-sessionid",
        "ipv4",
        "retry-all-errors",
    }
    values = {
        "tls-max",
        "curves",
        "noproxy",
        "proto",
        "resolve",
        "cacert",
        "connect-timeout",
        "max-time",
        "header",
        "variable",
        "expand-data-raw",
        "retry",
        "retry-delay",
        "retry-max-time",
        "output",
        "write-out",
    }
    lines = []
    i = 2
    while i < len(command):
        item = command[i]
        i += 1
        if item.startswith("https://"):
            name, value = "url", item
        elif item.startswith("--") and item[2:] in flags:
            lines.append(item[2:])
            continue
        elif item.startswith("--") and item[2:] in values and i < len(command):
            name, value = item[2:], command[i]
            i += 1
        else:
            raise ValueError("unrecognized curl config option")
        if any(c in value for c in "\r\n\0"):
            raise ValueError("control character in curl config")
        lines.append(name + " = " + json.dumps(value, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def _validate_case_client(
    case: Mapping[str, Any], client: Mapping[str, Any], allowed_group_ids: Sequence[int]
) -> None:
    event_for(case.get("script"), 1)
    if (
        case.get("cap_profile") not in ("stable-both", "hybrid-off", "hybrid-on")
        or type(case.get("after_connections", 1)) is not int
        or case.get("after_connections", 1) < 1
        or client.get("stack") not in ("curl", "go", "java")
        or type(client.get("command")) is not list
        or not client["command"]
        or any(type(s) is not str or not s for s in client["command"])
        or not Path(client["command"][0]).is_absolute()
        or not allowed_group_ids
        or any(type(g) is not int or g not in (4588, 29) for g in allowed_group_ids)
    ):
        raise ValueError("invalid client, case or original group policy")


def _client_input(
    client: Mapping[str, Any], relay: _ClientRelay, ca: Path, operation: Operation, output: Path
) -> tuple[list[str], bytes]:
    if client["stack"] == "curl":
        groups = tuple(
            {"H": "X25519MLKEM768", "C": "X25519"}[g] for g in client.get("groups", ["H"])
        )
        argv = curl_command(
            curl=Path(client["command"][0]),
            profile=client["profile"],
            port=cast(int, relay.port),
            ca=ca,
            operation_id=operation.operation_id,
            payload=operation.payload,
            groups=groups,
        )
        argv[-1:-1] = [
            "--output",
            (output / "response.raw").as_posix(),
            "--write-out",
            "%{json}",
        ]
        argv[argv.index("--cacert") + 1] = ca.as_posix()
        data = curl_config(argv).encode()
        command = [argv[0], "-q", "--config", "-"]
        (output / "client.config").write_bytes(data)
    else:
        command = [
            *client["command"],
            "--port",
            str(relay.port),
            "--ca",
            str(ca),
            "--operation",
            operation.operation_id,
            "--groups",
            ",".join(client.get("groups", ["H"])),
            "--profile",
            client["profile"],
        ]
        data = json.dumps({"payload_b64": base64.b64encode(operation.payload).decode()}).encode()
    return command, data


def _invoke_client(command: Sequence[str], data: bytes) -> _Record:
    started = time.monotonic_ns()
    try:
        # The validated absolute executable and argument list run without a shell.
        p = subprocess.run(command, input=data, capture_output=True, timeout=30)  # noqa: S603
        raw: _Record = dict(
            returncode=p.returncode,
            stdout=p.stdout.decode("utf8", "replace"),
            stderr=p.stderr.decode("utf8", "replace"),
            error=None,
        )
    except subprocess.TimeoutExpired as e:
        raw = dict(
            returncode=None,
            stdout=(e.stdout or b"").decode("utf8", "replace"),
            stderr=(e.stderr or b"").decode("utf8", "replace"),
            error="client timeout",
        )
    except OSError as e:
        raw = dict(returncode=None, stdout="", stderr="", error=repr(e))
    raw.update(started_ns=started, finished_ns=time.monotonic_ns(), command=command)
    return raw


def _close_resources(relay: SequenceRelay | None, server: SequenceServer | None) -> bool:
    cleanup = True
    for resource in (relay, server):
        if resource is not None:
            try:
                cleanup = resource.close() and cleanup
            except Exception:
                cleanup = False
    return cleanup


def run_case(
    case: Mapping[str, Any],
    client: Mapping[str, Any],
    output: Path | str,
    *,
    operation: Operation | None = None,
    allowed_group_ids: Sequence[int] = (4588,),
    curl: Path = CURL,
    openssl: Path = OPENSSL,
    relay_factory: Callable[..., SequenceRelay] | None = None,
) -> _Record:
    """Measure a local case; output is created once, never overwrites evidence."""
    _validate_case_client(case, client, allowed_group_ids)
    operation = Operation.create() if operation is None else operation
    if not isinstance(operation, Operation):
        raise ValueError("invalid operation")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    origin = time.monotonic_ns()
    run_id = uuid.uuid4().hex
    aid = operation.operation_id + ":1"
    server: SequenceServer | None = None
    relay: SequenceRelay | None = None
    cleanup = True
    raw: _Record = {}
    try:
        measured_curl = Path(client["command"][0]) if client["stack"] == "curl" else Path(curl)
        environment = _environment(measured_curl, Path(openssl), origin)
        setup = output / "setup"
        setup.mkdir()
        ca, cert, key = make_certificates(openssl, setup)
        server = SequenceServer(
            cert,
            key,
            operation,
            script=case["script"],
            cap_profile=case["cap_profile"],
            after_connections=case.get("after_connections", 1),
            capture_plaintext=True,
            attempt_id=aid,
            run_id=run_id,
        )
        server.start()
        factory = SequenceRelay if relay_factory is None else relay_factory
        relay = factory(server.server_port, case["script"], aid)
        relay.start()
        command, data = _client_input(client, relay, ca, operation, output)
        raw = _invoke_client(command, data)
    except Exception as e:
        # A failed setup is still an execution record, never a vanished row.
        write_json(output / "failure.raw.json", dict(error=repr(e), stage="setup_or_invocation"))
        raise
    finally:
        cleanup = _close_resources(relay, server)
    capture = server.capture_snapshot()
    server_ports = [
        e["details"]["peer_port"] for e in capture["events"] if e["kind"] == "tcp_accept"
    ]
    relay_ports = [o["upstream_local_port"] for o in relay.observations]
    ordering_ok = server_ports == relay_ports
    # Automatic clients may create overlapping connections. Do not pretend the
    # server's accept-order schedule was the relay's schedule when orders differ.
    write_json(output / "execution-checks.json", dict(connection_order_matches=ordering_ok))
    envelope = dict(
        schema="operation-evidence/v3",
        operation_id=operation.operation_id,
        payload_sha256=operation.payload_sha256,
        allowed_group_ids=list(allowed_group_ids),
        server_capture=capture,
        capability_events=copy.deepcopy(server.capability_events),
        wire=dict(observations=copy.deepcopy(relay.observations), complete=cleanup and ordering_ok),
        cleanup_ok=cleanup,
        client_invocations=[raw],
    )
    write_json(output / "evidence.json", envelope)
    write_json(output / "client.raw.json", raw)
    write_json(output / "environment.json", environment)
    write_json(output / "case.json", dict(case=case, client=client))
    from .evidence_v3 import assess

    verdict = assess(envelope)
    write_json(output / "verdict.json", verdict)
    # Keys are ephemeral and excluded from the public evidence manifest.
    manifest = {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in output.rglob("*")
        if p.is_file() and not p.name.endswith("-key.pem")
    }
    write_json(output / "artifacts.json", manifest)
    return dict(envelope=envelope, verdict=verdict, output=str(output))
