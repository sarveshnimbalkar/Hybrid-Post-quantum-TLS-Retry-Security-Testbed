"""Observe normal Go HTTP/TLS shutdown without altering the client or endpoint I/O."""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import os
import platform
import secrets
import socket
import ssl
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import FrameType
from typing import Any

from tools.platform_checks import check, normal_tls
from tools.platform_checks import existing_clients as clients

COUNT = 12


class Trace:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def add(self, stage: str, **values: Any) -> None:
        with self.lock:
            self.events.append(
                dict(stage=stage, monotonic_ns=time.monotonic_ns(), utc_ns=time.time_ns(), **values)
            )

    def profile(self, frame: FrameType, event: str, arg: Any) -> None:
        name = frame.f_code.co_name
        selected = name in ("wrap_socket", "do_handshake", "sendall", "unwrap")
        if not selected or Path(frame.f_code.co_filename).name != "ssl.py":
            return
        if event in ("call", "return"):
            values: dict[str, Any] = dict(returned_none=arg is None) if event == "return" else {}
            if name == "sendall" and event == "call":
                data = frame.f_locals.get("data")
                if isinstance(data, (bytes, bytearray, memoryview)):
                    values["bytes"] = len(data)
            self.add(f"ssl.{name}.{event}", **values)
        elif name == "unwrap" and getattr(arg, "__name__", None) == "shutdown":
            self.add(f"ssl.unwrap.{event}.shutdown")


def serve(
    listener: socket.socket,
    context: ssl.SSLContext,
    stop: threading.Event,
    response: bytes,
    trace: Trace,
) -> list[dict[str, Any]]:
    captures: list[dict[str, Any]] = []
    while True:
        try:
            raw, peer = listener.accept()
        except TimeoutError:
            if stop.is_set():
                return captures
            continue
        trace.add("tcp.accept", peer=list(peer), local=list(raw.getsockname()))
        previous = sys.getprofile()
        try:
            sys.setprofile(trace.profile)
            captures.append(clients.serve_one(raw, context, response))
        except (OSError, ValueError, http.client.HTTPException) as error:
            captures.append(dict(error=f"{type(error).__name__}: {error}"))
        finally:
            sys.setprofile(previous)
        trace.add("endpoint.handler_return", error=captures[-1].get("error"))


def assess(
    process: Any,
    captures: list[dict[str, Any]],
    operation: str,
    body: bytes,
    response: bytes,
) -> dict[str, Any]:
    errors = []
    try:
        clients.validate_client("go", process, response)
        client_ok = True
    except (RuntimeError, ValueError, KeyError) as error:
        client_ok = False
        errors.append(f"client: {error}")
    request_ok = (
        len(captures) == 1
        and captures[0].get("request_line") == f"POST /operations/{operation} HTTP/1.1\r\n"
        and captures[0].get("body_b64") == base64.b64encode(body).decode("ascii")
        and captures[0].get("session", {}).get("protocol") == "TLSv1.3"
    )
    try:
        clients.validate_capture(captures, operation, body)
        strict_ok = client_ok
    except (ValueError, KeyError) as error:
        strict_ok = False
        errors.append(f"endpoint: {error}")
    return dict(
        application_complete=client_ok and request_ok,
        strict_pass=strict_ok,
        connection_count=len(captures),
        shutdown_errors=[row["error"] for row in captures if row.get("error")],
        errors=errors,
    )


def observe(
    executable: Path,
    build: Path,
    env: dict[str, str],
    output: Path,
    index: int,
) -> dict[str, Any]:
    operation = secrets.token_hex(16)
    body = clients.request_body(operation, index % 3)
    response = json.dumps(dict(operation_id=operation, ok=True)).encode("ascii") + b"\n"
    envelope = json.dumps(dict(payload_b64=base64.b64encode(body).decode("ascii"))).encode("ascii")
    _, context = normal_tls.contexts(build)
    trace = Trace()
    stop = threading.Event()
    output.mkdir()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(4)
        listener.settimeout(0.1)
        argv = clients.client_argv(
            "go", executable, build, listener.getsockname()[1], operation, body
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(serve, listener, context, stop, response, trace)
            trace.add("client.process_start")
            try:
                process = clients.execute(argv, env=env, payload=envelope)
            finally:
                stop.set()
            trace.add("client.process_return", returncode=process.returncode)
            captures = future.result(timeout=8)
    (output / "stdout.bin").write_bytes(process.stdout)
    (output / "stderr.bin").write_bytes(process.stderr)
    assessment = assess(process, captures, operation, body, response)
    client = json.loads(process.stdout) if process.stdout.strip() else {}
    record = dict(
        case=index + 1,
        sample=index % 3,
        argv=argv,
        captures=captures,
        events=trace.events,
        assessment=assessment,
        request_sha256=hashlib.sha256(body).hexdigest(),
        client_attempt_finished_at=[row.get("finished_at") for row in client.get("attempts", [])],
    )
    check.write_json(output / "observation.json", record)
    return assessment


def summarize(rows: list[dict[str, Any]], source_unchanged: bool) -> dict[str, Any]:
    return dict(
        complete=len(rows) == COUNT,
        declared_count=COUNT,
        observed_count=len(rows),
        application_completed=sum(row["application_complete"] is True for row in rows),
        strict_passed=sum(row["strict_pass"] is True for row in rows),
        endpoint_errors=sum(bool(row["shutdown_errors"]) for row in rows),
        all_clean=len(rows) == COUNT
        and source_unchanged
        and all(row["strict_pass"] is True for row in rows),
        source_unchanged=source_unchanged,
    )


def run(output: Path, home: Path | None, go: Path | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    before = clients.hashes()
    observer_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    inventory: dict[str, Any] = dict(
        system=platform.system(),
        machine=platform.machine(),
        python=sys.version,
        openssl=ssl.OPENSSL_VERSION,
        source_sha256=before,
        observer_sha256=observer_hash,
        method="read-only Python profile events; original serve_one I/O unchanged",
    )
    rows: list[dict[str, Any]] = []
    errors = []
    env = dict(
        os.environ,
        NORMAL_TLS_STORE_PASSWORD=secrets.token_hex(24),
        GOTOOLCHAIN="local",
        GOPROXY="off",
        GOSUMDB="off",
    )
    try:
        selected_home = clients.java_home(home)
        with tempfile.TemporaryDirectory(prefix="go-normal-shutdown-") as directory:
            build = Path(directory)
            java, inventory["jdk"] = clients.fixture(build, selected_home, env)
            executable, inventory["go"] = clients.prepare(
                "go", build, java, selected_home, go, None, env
            )
            for index in range(COUNT):
                try:
                    row = observe(executable, build, env, output / f"request-{index + 1:02}", index)
                except Exception as error:
                    # Retain every failed observation; never retry or erase one to obtain PASS.
                    row = dict(
                        application_complete=False,
                        strict_pass=False,
                        shutdown_errors=[],
                        errors=[f"{type(error).__name__}: {error}"],
                    )
                rows.append(row)
    except Exception as error:
        # An unavailable runtime/setup is a diagnostic failure, not a skipped case.
        errors.append(f"{type(error).__name__}: {error}")
    after = clients.hashes()
    unchanged = (
        before == after and observer_hash == hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    )
    summary = summarize(rows, unchanged)
    summary["errors"] = errors
    if errors:
        summary["all_clean"] = False
    inventory["source_after_sha256"] = after
    check.write_json(output / "inventory.json", inventory)
    check.write_json(output / "summary.json", summary)
    check.write_json(output / "cases.json", rows)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--go", type=Path)
    args = parser.parse_args()
    summary = run(args.output.resolve(), args.java_home, args.go)
    print(json.dumps(summary, indent=2))
    return 0 if summary["all_clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
