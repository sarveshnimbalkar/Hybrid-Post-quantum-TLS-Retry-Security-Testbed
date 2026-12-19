"""Standalone Python/Java ordinary TCP inventory and interoperability checks."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LIMIT = 8192
TIMEOUT = 5.0
PAYLOADS = (b"", "Java/Python é\r\n".encode() + b"\x00\xff", bytes(range(256)) * 16)


def discover(home: Path | None, *, windows: bool) -> tuple[Path, Path]:
    suffix = ".exe" if windows else ""
    if home is not None:
        paths = [home / "bin" / (name + suffix) for name in ("java", "javac")]
    else:
        selected = [shutil.which(name + suffix) for name in ("java", "javac")]
        if any(path is None for path in selected):
            raise FileNotFoundError("A JDK with java and javac is required; use --java-home")
        paths = [Path(str(path)) for path in selected]
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(str(path))
    if paths[0].resolve().parent != paths[1].resolve().parent:
        raise ValueError("java and javac must share a bin directory; use --java-home")
    return paths[0].absolute(), paths[1].absolute()


def command(argv: list[str]) -> dict[str, Any]:
    # Selected local executables receive fixed arguments; no shell is involved.
    result = subprocess.run(argv, capture_output=True, text=True, timeout=15, check=False)  # noqa: S603
    return dict(argv=argv, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)


def receive(sock: socket.socket, count: int) -> bytes:
    result = bytearray()
    while len(result) < count:
        chunk = sock.recv(count - len(result))
        if not chunk:
            raise EOFError("incomplete frame")
        result.extend(chunk)
    return bytes(result)


def frame(sock: socket.socket) -> bytes:
    size = struct.unpack("!I", receive(sock, 4))[0]
    if size > LIMIT:
        raise ValueError("frame exceeds diagnostic limit")
    return receive(sock, size)


def python_echo(listener: socket.socket, expected: bytes) -> None:
    with listener.accept()[0] as conn:
        conn.settimeout(TIMEOUT)
        data = frame(conn)
        if data != expected or conn.recv(1) != b"":
            raise ValueError("request bytes or orderly EOF mismatch")
        conn.sendall(struct.pack("!I", len(data)) + data)
        conn.shutdown(socket.SHUT_WR)


def java_client(java: Path, build: Path, payload: bytes) -> dict[str, Any]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(TIMEOUT)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(python_echo, listener, payload)
            result = command(
                [
                    str(java),
                    "-cp",
                    str(build),
                    "LoopbackProbe",
                    "client",
                    str(listener.getsockname()[1]),
                    base64.b64encode(payload).decode("ascii"),
                ]
            )
            future.result(timeout=TIMEOUT + 1)
    if result["returncode"] != 0 or result["stdout"].strip() != f"OK client bytes={len(payload)}":
        raise RuntimeError("Java client failed: " + json.dumps(result))
    return dict(direction="java_to_python", bytes=len(payload), passed=True, process=result)


def stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
    for stream in (process.stdout, process.stderr):
        if stream is not None:
            stream.close()


def await_port(path: Path, process: subprocess.Popen[str]) -> int:
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        if path.is_file():
            try:
                value = path.read_text(encoding="ascii")
            except PermissionError:
                # Windows sharing locks may be transient; the deadline still applies.
                value = ""
            if value.endswith("\n") and value.strip().isdecimal():
                port = int(value.strip())
                if 1 <= port <= 65535:
                    return port
                raise ValueError("invalid listener port")
        if process.poll() is not None:
            _, stderr = process.communicate(timeout=1)
            raise RuntimeError("Java server exited before readiness: " + stderr)
        time.sleep(0.01)
    raise TimeoutError("Java server readiness timed out")


def java_server(java: Path, build: Path, payload: bytes, port_file: Path) -> dict[str, Any]:
    argv = [
        str(java),
        "-cp",
        str(build),
        "LoopbackProbe",
        "server",
        str(port_file),
        base64.b64encode(payload).decode("ascii"),
    ]
    # This helper is compiled from the adjacent fixed source; no shell is involved.
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)  # noqa: S603
    try:
        port = await_port(port_file, process)
        with socket.create_connection(("127.0.0.1", port), timeout=TIMEOUT) as conn:
            conn.sendall(struct.pack("!I", len(payload)) + payload)
            conn.shutdown(socket.SHUT_WR)
            if frame(conn) != payload or conn.recv(1) != b"":
                raise ValueError("response bytes or orderly EOF mismatch")
        stdout, stderr = process.communicate(timeout=TIMEOUT + 1)
        if process.returncode != 0 or stdout.strip() != f"OK server bytes={len(payload)}":
            raise RuntimeError("Java server failed: " + stderr)
        return dict(
            direction="python_to_java",
            bytes=len(payload),
            passed=True,
            process=dict(argv=argv, returncode=process.returncode, stdout=stdout, stderr=stderr),
        )
    finally:
        stop(process)


def source_hashes() -> dict[str, str]:
    return {
        name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        for name in ("check.py", "LoopbackProbe.java")
    }


def write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def run(output: Path, java_home: Path | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    inventory: dict[str, Any] = dict(
        python=sys.version,
        python_executable=sys.executable,
        system=platform.system(),
        release=platform.release(),
        machine=platform.machine(),
        source_sha256=source_hashes(),
        scope="ordinary IPv4 loopback TCP framing and cooperative EOF; no TLS or fault injection",
    )
    results: dict[str, Any] = dict(passed=False, checks=[], errors=[])
    try:
        java, javac = discover(java_home, windows=os.name == "nt")
        inventory["java"] = command([str(java), "-version"])
        inventory["javac"] = command([str(javac), "-version"])
        if inventory["java"]["returncode"] or inventory["javac"]["returncode"]:
            raise RuntimeError("Selected JDK is unavailable; use a native JDK via --java-home")
        with tempfile.TemporaryDirectory(prefix="ordinary-java-interop-") as directory:
            build = Path(directory)
            compiled = command([str(javac), "-d", str(build), str(HERE / "LoopbackProbe.java")])
            inventory["compile"] = compiled
            if compiled["returncode"]:
                raise RuntimeError("Standalone helper compilation failed")
            for index, payload in enumerate(PAYLOADS):
                results["checks"].append(java_client(java, build, payload))
                results["checks"].append(
                    java_server(java, build, payload, build / f"port-{index}.txt")
                )
        results["passed"] = len(results["checks"]) == 6
    except Exception as error:
        # This standalone report preserves failure; missing runtimes never count as PASS.
        results["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        inventory["source_after_sha256"] = source_hashes()
        results["source_unchanged"] = inventory["source_sha256"] == inventory["source_after_sha256"]
        if not results["source_unchanged"]:
            results["passed"] = False
            results["errors"].append("Diagnostic source changed during execution")
        write_json(output / "inventory.json", inventory)
        write_json(output / "result.json", results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New directory; existing results are never overwritten",
    )
    parser.add_argument(
        "--java-home",
        type=Path,
        default=Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None,
    )
    args = parser.parse_args()
    # Standalone invocation must explain unsupported interpreters explicitly.
    if sys.version_info < (3, 11):  # noqa: UP036
        parser.error("Python 3.11 or newer is required")
    result = run(args.output, args.java_home)
    print(
        json.dumps(
            dict(
                passed=result["passed"],
                checks=len(result["checks"]),
                errors=result["errors"],
                output=str(args.output),
            ),
            indent=2,
        )
    )
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
