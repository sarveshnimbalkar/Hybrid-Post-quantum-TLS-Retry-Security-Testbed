"""Standalone normal authenticated TLS 1.3 interoperability; no model imports."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import secrets
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING or __package__:
    from tools.platform_checks import check as tcp
else:
    import check as tcp

HERE = Path(__file__).resolve().parent


def hashes() -> dict[str, str]:
    return {
        name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        for name in ("normal_tls.py", "NormalTlsProbe.java", "check.py")
    }


def command(argv: list[str], env: dict[str, str]) -> dict[str, Any]:
    # Only selected native JDK executables and fixed helper commands; no shell.
    result = subprocess.run(  # noqa: S603
        argv, env=env, capture_output=True, text=True, timeout=30, check=False
    )
    if result.returncode:
        raise RuntimeError(f"{Path(argv[0]).name} exited {result.returncode}: {result.stderr}")
    return dict(argv=argv, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)


def contexts(build: Path) -> tuple[ssl.SSLContext, ssl.SSLContext]:
    client = ssl.create_default_context(cafile=str(build / "cert.pem"))
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(build / "cert.pem", build / "key.pem")
    for context in (client, server):
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.maximum_version = ssl.TLSVersion.TLSv1_3
    return client, server


def python_server(
    listener: socket.socket, context: ssl.SSLContext, payload: bytes
) -> dict[str, Any]:
    with listener.accept()[0] as raw:
        raw.settimeout(tcp.TIMEOUT)
        with context.wrap_socket(raw, server_side=True) as conn:
            if tcp.frame(conn) != payload:
                raise ValueError("TLS request bytes differ")
            conn.sendall(struct.pack("!I", len(payload)) + payload)
            negotiated = session(conn)
            conn.unwrap().close()
    return negotiated


def session(conn: ssl.SSLSocket) -> dict[str, Any]:
    cipher = conn.cipher()
    if cipher is None:
        raise RuntimeError("TLS session has no negotiated cipher")
    return dict(protocol=conn.version(), cipher=cipher[0])


def row(
    direction: str, payload: bytes, process: dict[str, Any], python: dict[str, Any]
) -> dict[str, Any]:
    java = json.loads(process["stdout"])
    if (
        java["protocol"] != "TLSv1.3"
        or python["protocol"] != "TLSv1.3"
        or java["cipher"] != python["cipher"]
        or java["bytes"] != len(payload)
        or java["role"] != ("client" if direction == "java_to_python" else "server")
    ):
        raise ValueError("negotiated TLS session or exchange record differs")
    return dict(direction=direction, bytes=len(payload), passed=True, java=java, python=python)


def exchange(
    java: Path, build: Path, env: dict[str, str], payload: bytes, index: int
) -> list[dict[str, Any]]:
    client, server = contexts(build)
    prefix = [str(java), "-cp", str(build), "NormalTlsProbe"]
    store = str(build / "fixture.p12")
    encoded = base64.b64encode(payload).decode("ascii")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(tcp.TIMEOUT)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(python_server, listener, server, payload)
            process = command(
                prefix + ["client", store, str(listener.getsockname()[1]), encoded], env
            )
            first = row("java_to_python", payload, process, future.result(timeout=6))
    port_file = build / f"tls-port-{index}.txt"
    argv = prefix + ["server", store, str(port_file), encoded]
    # Cooperative standalone helper only; no shell or testbed process is invoked.
    child = subprocess.Popen(  # noqa: S603
        argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    try:
        port = tcp.await_port(port_file, child)
        with (
            socket.create_connection(("127.0.0.1", port), timeout=tcp.TIMEOUT) as raw,
            client.wrap_socket(raw, server_hostname="localhost") as conn,
        ):
            conn.sendall(struct.pack("!I", len(payload)) + payload)
            if tcp.frame(conn) != payload:
                raise ValueError("TLS echo bytes differ")
            negotiated = session(conn)
            conn.unwrap().close()
        stdout, stderr = child.communicate(timeout=6)
        if child.returncode:
            raise RuntimeError("Java TLS server failed: " + stderr)
        second = row("python_to_java", payload, dict(stdout=stdout), negotiated)
    finally:
        tcp.stop(child)
    return [first, second]


def run(output: Path, home: Path | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    inventory: dict[str, Any] = dict(
        python=sys.version,
        system=platform.system(),
        release=platform.release(),
        machine=platform.machine(),
        openssl=ssl.OPENSSL_VERSION,
        source_sha256=hashes(),
        scope="normal loopback TLS 1.3, verified server certificate/hostname; library defaults",
    )
    result: dict[str, Any] = dict(passed=False, checks=[], errors=[])
    try:
        java, javac = tcp.discover(home, windows=os.name == "nt")
        keytool = java.parent / ("keytool.exe" if os.name == "nt" else "keytool")
        env = dict(os.environ, NORMAL_TLS_STORE_PASSWORD=secrets.token_hex(24))
        inventory["java"] = command([str(java), "-version"], env)
        inventory["javac"] = command([str(javac), "-version"], env)
        with tempfile.TemporaryDirectory(prefix="normal-tls-interop-") as directory:
            build = Path(directory)
            inventory["compile"] = command(
                [str(javac), "-d", str(build), str(HERE / "NormalTlsProbe.java")], env
            )
            inventory["fixture"] = command(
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
            command(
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
            for index, payload in enumerate(tcp.PAYLOADS):
                result["checks"].extend(exchange(java, build, env, payload, index))
        result["passed"] = len(result["checks"]) == 6
    except Exception as error:
        # Report every ordinary failure as failed; never skip unavailable runtimes.
        result["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        inventory["source_after_sha256"] = hashes()
        result["source_unchanged"] = inventory["source_sha256"] == inventory["source_after_sha256"]
        if not result["source_unchanged"]:
            result["passed"] = False
            result["errors"].append("Standalone sources changed during execution")
        tcp.write_json(output / "inventory.json", inventory)
        tcp.write_json(output / "result.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, default=os.environ.get("JAVA_HOME"))
    args = parser.parse_args()
    if sys.version_info < (3, 11):  # noqa: UP036
        parser.error("Python 3.11 or newer is required")
    result = run(args.output, args.java_home)
    print(
        json.dumps(
            dict(passed=result["passed"], checks=len(result["checks"]), errors=result["errors"])
        )
    )
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
