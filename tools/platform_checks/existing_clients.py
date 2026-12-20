"""Verify existing clients' successful normal TLS requests, without model experiments.

Run as: python -m tools.platform_checks.existing_clients --output NEW_DIRECTORY
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import os
import platform
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pqc_model.clients_v3 import curl_command
from tools.platform_checks import check, manage, normal_tls

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "clients/java/Phase3Client.java",
    "clients/go/main.go",
    "clients/go/go.mod",
    "pqc_model/clients_v3.py",
    "tools/platform_checks/existing_clients.py",
    "tools/platform_checks/normal_tls.py",
    "tools/platform_checks/NormalTlsProbe.java",
    "tools/platform_checks/check.py",
    "tools/platform_checks/manage.py",
)


def hashes() -> dict[str, str]:
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCE_FILES}


def execute(
    argv: list[str],
    *,
    env: dict[str, str],
    payload: bytes | None = None,
    timeout: int = 30,
    cwd: Path = ROOT,
) -> subprocess.CompletedProcess[bytes]:
    # Only selected native toolchains and fixed normal client commands, without a shell.
    return subprocess.run(  # noqa: S603
        argv,
        input=payload,
        env=env,
        cwd=cwd,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def checked(
    argv: list[str], env: dict[str, str], *, timeout: int = 30, cwd: Path = ROOT
) -> dict[str, Any]:
    result = execute(argv, env=env, timeout=timeout, cwd=cwd)
    record = dict(
        argv=argv,
        returncode=result.returncode,
        stdout=result.stdout.decode("utf-8", "replace"),
        stderr=result.stderr.decode("utf-8", "replace"),
    )
    if result.returncode:
        raise RuntimeError(json.dumps(record))
    return record


def java_home(explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    arches = (
        ("ARM64", "X64") if platform.machine().lower() in ("arm64", "aarch64") else ("X64", "ARM64")
    )
    for major in (25, 21):
        for arch in arches:
            value = os.environ.get(f"JAVA_HOME_{major}_{arch}")
            if value and Path(value).is_dir():
                return Path(value).resolve()
    return Path(manage.select_home(None, manage.read_state(ROOT))[0])


def curl_candidates(explicit: Path | None) -> list[Path]:
    if explicit is not None:
        return [explicit.expanduser().resolve()]
    result = []
    selected = shutil.which("curl")
    if selected:
        result.append(Path(selected))
    result.extend(
        Path(value)
        for value in (
            "/opt/homebrew/opt/curl/bin/curl",
            "/usr/local/opt/curl/bin/curl",
            r"C:\Program Files\Git\mingw64\bin\curl.exe",
            r"C:\msys64\ucrt64\bin\curl.exe",
            r"C:\msys64\mingw64\bin\curl.exe",
        )
    )
    return list(dict.fromkeys(path.resolve() for path in result if path.is_file()))


def select_curl(explicit: Path | None, env: dict[str, str]) -> tuple[Path, list[dict[str, Any]]]:
    probes = []
    for path in curl_candidates(explicit):
        record = checked([str(path), "--version"], env)
        probes.append(record)
        version = re.search(r"^curl (\d+)\.(\d+)\.(\d+)", record["stdout"])
        backend = re.search(r"OpenSSL/(\d+)\.(\d+)\.(\d+)", record["stdout"])
        if (
            version
            and tuple(map(int, version.groups())) >= (8, 13, 0)
            and backend
            and tuple(map(int, backend.groups())) >= (3, 5, 0)
        ):
            return path, probes
    raise RuntimeError(
        "Unchanged curl argv requires curl 8.13+ with OpenSSL 3.5+; probes=" + json.dumps(probes)
    )


def fixture(build: Path, home: Path, env: dict[str, str]) -> tuple[Path, dict[str, Any]]:
    java, javac = check.discover(home, windows=os.name == "nt")
    keytool = home / "bin" / ("keytool.exe" if os.name == "nt" else "keytool")
    metadata = dict(
        java=checked([str(java), "-version"], env), javac=checked([str(javac), "-version"], env)
    )
    checked(
        [str(javac), "-d", str(build), str(ROOT / "tools/platform_checks/NormalTlsProbe.java")], env
    )
    checked(
        [
            str(keytool),
            "-genkeypair",
            "-alias",
            "fixture",
            "-keyalg",
            "RSA",
            "-keysize",
            "2048",
            "-sigalg",
            "SHA256withRSA",
            "-validity",
            "2",
            "-dname",
            "CN=localhost",
            "-ext",
            "SAN=dns:localhost,ip:127.0.0.1",
            "-storetype",
            "PKCS12",
            "-keystore",
            str(build / "fixture.p12"),
            "-storepass:env",
            "NORMAL_TLS_STORE_PASSWORD",
            "-noprompt",
        ],
        env,
    )
    checked(
        [
            str(java),
            "-cp",
            str(build),
            "NormalTlsProbe",
            "export",
            str(build / "fixture.p12"),
            str(build),
        ],
        env,
    )
    if os.name != "nt":
        (build / "key.pem").chmod(0o600)
    return java, metadata


def prepare(
    kind: str,
    build: Path,
    java: Path,
    home: Path,
    go: Path | None,
    curl: Path | None,
    env: dict[str, str],
) -> tuple[Path, dict[str, Any]]:
    if kind == "java":
        _, javac = check.discover(home, windows=os.name == "nt")
        record = checked(
            [str(javac), "-d", str(build), str(ROOT / "clients/java/Phase3Client.java")], env
        )
        return java, dict(compile=record)
    if kind == "curl":
        selected, probes = select_curl(curl, env)
        return selected, dict(probes=probes)
    selected_go = str(go.expanduser().resolve()) if go is not None else shutil.which("go")
    if not selected_go:
        raise FileNotFoundError("Existing Go client requires a native Go 1.27+ toolchain")
    version = checked([selected_go, "version"], env)
    binary = build / ("existing-go.exe" if os.name == "nt" else "existing-go")
    compiled = checked(
        [selected_go, "build", "-mod=readonly", "-o", str(binary), "main.go"],
        env,
        timeout=180,
        cwd=ROOT / "clients/go",
    )
    return binary, dict(version=version, compile=compiled)


def serve_one(raw: socket.socket, context: ssl.SSLContext, response: bytes) -> dict[str, Any]:
    with raw:
        raw.settimeout(5)
        with context.wrap_socket(raw, server_side=True) as conn:
            with conn.makefile("rb") as stream:
                request = stream.readline(4096)
                headers = http.client.parse_headers(stream)
                length = int(headers.get("Content-Length", "-1"))
                if not 0 <= length <= 8192:
                    raise ValueError("normal request requires fixed bounded Content-Length")
                body = stream.read(length)
            session = normal_tls.session(conn)
            # All valid normal requests receive the same successful response. No injected conditions.
            conn.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(response)).encode("ascii")
                + b"\r\nConnection: close\r\n\r\n"
                + response
            )
            capture = dict(
                request_line=request.decode("ascii"),
                body_b64=base64.b64encode(body).decode("ascii"),
                body_sha256=hashlib.sha256(body).hexdigest(),
                session=session,
            )
            try:
                conn.unwrap().close()
            except OSError as error:
                # Keep the completed HTTP observation and the shutdown failure. Acceptance still fails.
                capture["error"] = f"TLS shutdown: {type(error).__name__}: {error}"
            return capture


def serve(
    listener: socket.socket,
    context: ssl.SSLContext,
    stop: threading.Event,
    response: bytes,
) -> list[dict[str, Any]]:
    captures: list[dict[str, Any]] = []
    while True:
        try:
            raw, _ = listener.accept()
        except TimeoutError:
            if stop.is_set():
                return captures
            continue
        try:
            captures.append(serve_one(raw, context, response))
        except (OSError, ValueError, http.client.HTTPException) as error:
            captures.append(dict(error=f"{type(error).__name__}: {error}"))


def client_argv(
    kind: str, executable: Path, build: Path, port: int, operation: str, body: bytes
) -> list[str]:
    ca = (build / "cert.pem").resolve()
    if kind == "curl":
        return list(
            curl_command(
                curl=executable.resolve(),
                profile="curl-default-retries",
                port=port,
                ca=ca,
                operation_id=operation,
                payload=body,
                groups=("X25519MLKEM768", "X25519"),
            )
        )
    prefix = [str(executable)]
    if kind == "java":
        prefix += ["-cp", str(build), "Phase3Client"]
    return prefix + [
        "--port",
        str(port),
        "--ca",
        str(ca),
        "--operation",
        operation,
        "--groups",
        "H,C",
        "--profile",
        "default",
    ]


def validate_client(kind: str, result: subprocess.CompletedProcess[bytes], response: bytes) -> None:
    if result.returncode:
        raise RuntimeError(
            f"{kind} process exited {result.returncode}; inspect retained stdout/stderr"
        )
    if kind == "curl":
        if result.stdout != response:
            raise ValueError("curl response bytes differ")
        return
    output = json.loads(result.stdout)
    attempts = output.get("attempts")
    if not isinstance(attempts, list) or len(attempts) != 1:
        raise ValueError("Expected exactly one normal client attempt")
    if attempts[0].get("status") != 200 or attempts[0].get("error") not in (None, ""):
        raise ValueError("Normal client attempt did not complete successfully")
    if kind == "java":
        if output.get("success") is not True or output.get("guard_blocked") is not False:
            raise ValueError("Java did not report normal completion")
    elif base64.b64decode(attempts[0]["response_b64"], validate=True) != response:
        raise ValueError("Go response bytes differ")


def validate_capture(captures: list[dict[str, Any]], operation: str, body: bytes) -> None:
    if (
        len(captures) != 1
        or captures[0].get("error")
        or captures[0]["request_line"] != f"POST /operations/{operation} HTTP/1.1\r\n"
        or base64.b64decode(captures[0]["body_b64"], validate=True) != body
        or captures[0]["session"]["protocol"] != "TLSv1.3"
    ):
        raise ValueError("Expected one TLS 1.3 connection with one exact normal HTTP request")


def request_body(operation: str, index: int) -> bytes:
    messages = ("normal request", "café\r\nnormal request", "x" * 2048)
    return json.dumps(
        dict(operation_id=operation, amount=1, message=messages[index]), ensure_ascii=False
    ).encode("utf-8")


def normal_request(
    kind: str,
    executable: Path,
    build: Path,
    env: dict[str, str],
    output: Path,
    index: int,
) -> dict[str, Any]:
    operation = secrets.token_hex(16)
    body = request_body(operation, index)
    response = json.dumps(dict(operation_id=operation, ok=True)).encode("ascii") + b"\n"
    envelope = json.dumps(dict(payload_b64=base64.b64encode(body).decode("ascii"))).encode("ascii")
    _, context = normal_tls.contexts(build)
    stop = threading.Event()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(4)
        listener.settimeout(0.1)
        argv = client_argv(kind, executable, build, listener.getsockname()[1], operation, body)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(serve, listener, context, stop, response)
            try:
                result = execute(argv, env=env, payload=None if kind == "curl" else envelope)
            finally:
                stop.set()
            captures = future.result(timeout=8)
    output.mkdir()
    (output / "stdout.bin").write_bytes(result.stdout)
    (output / "stderr.bin").write_bytes(result.stderr)
    check.write_json(
        output / "exchange.json",
        dict(
            argv=argv,
            returncode=result.returncode,
            captures=captures,
            request_sha256=hashlib.sha256(body).hexdigest(),
        ),
    )
    validate_client(kind, result, response)
    validate_capture(captures, operation, body)
    return dict(
        passed=True,
        case=index + 1,
        connections=1,
        requests=1,
        request_sha256=hashlib.sha256(body).hexdigest(),
        protocol="TLSv1.3",
    )


def run(output: Path, home: Path | None, go: Path | None, curl: Path | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    inventory: dict[str, Any] = dict(
        system=platform.system(),
        machine=platform.machine(),
        python=sys.version,
        openssl=ssl.OPENSSL_VERSION,
        source_sha256=hashes(),
    )
    result: dict[str, Any] = dict(passed=False, clients={}, errors=[])
    env = dict(
        os.environ,
        NORMAL_TLS_STORE_PASSWORD=secrets.token_hex(24),
        GOTOOLCHAIN="local",
        GOPROXY="off",
        GOSUMDB="off",
    )
    try:
        selected_home = java_home(home)
        with tempfile.TemporaryDirectory(prefix="existing-normal-clients-") as directory:
            build = Path(directory)
            java, inventory["jdk"] = fixture(build, selected_home, env)
            for kind in ("java", "go", "curl"):
                outcome: dict[str, Any] = dict(passed=False, checks=[], errors=[])
                result["clients"][kind] = outcome
                try:
                    executable, inventory[kind] = prepare(
                        kind, build, java, selected_home, go, curl, env
                    )
                    for index in range(3):
                        outcome["checks"].append(
                            normal_request(
                                kind, executable, build, env, output / f"{kind}-{index + 1}", index
                            )
                        )
                    outcome["passed"] = len(outcome["checks"]) == 3
                except Exception as error:
                    # A failure in one dependency/client must not turn into PASS or hide other clients.
                    outcome["errors"].append(f"{type(error).__name__}: {error}")
        result["passed"] = len(result["clients"]) == 3 and all(
            row["passed"] for row in result["clients"].values()
        )
    except Exception as error:
        # Preserve setup failures as failed results. No substitutions or skipped clients.
        result["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        inventory["source_after_sha256"] = hashes()
        result["source_unchanged"] = inventory["source_sha256"] == inventory["source_after_sha256"]
        if not result["source_unchanged"]:
            result["passed"] = False
            result["errors"].append("Existing client or harness source changed")
        check.write_json(output / "inventory.json", inventory)
        check.write_json(output / "result.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--go", type=Path)
    parser.add_argument("--curl", type=Path, default=os.environ.get("PQC_NORMAL_CURL"))
    args = parser.parse_args()
    result = run(args.output.resolve(), args.java_home, args.go, args.curl)
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
