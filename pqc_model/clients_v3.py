"""Phase 3 client configuration and version preflight, without live experiments.

Three curl configurations share one TLS backend; they are not three stacks.
Inventory never admits a client: group-control and negotiated-group probes are
separate work that must precede any measured behavior campaign.
"""

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROFILES = ("curl-default-retries", "curl-retry", "curl-retry-all-errors")
GROUPS = ("X25519MLKEM768", "X25519")


def _absolute_path(value: object) -> str:
    if (
        not isinstance(value, Path)
        or not value.is_absolute()
        or any(c in str(value) for c in "\r\n\0")
    ):
        raise ValueError("tool and CA paths must be absolute without control characters")
    return str(value)


def curl_command(
    *,
    curl: Path,
    profile: str,
    port: int,
    ca: Path,
    operation_id: str,
    payload: bytes,
    groups: tuple[str, ...],
) -> list[str]:
    """Build a proposed argv; do not execute or assert observed client behavior.

    The default profile leaves curl's retry setting untouched. All profiles
    explicitly constrain transport, trust, endpoint and group offers, so this is
    NOT an unconstrained stock-client/default-TLS experiment. Callers must not
    execute this argv until the Phase 3 live runner and evidence linkage exist.
    """
    executable, certificate = _absolute_path(curl), _absolute_path(ca)
    if profile not in PROFILES or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid profile or loopback port")
    if type(operation_id) is not str or not re.fullmatch("[a-f0-9]{32}", operation_id):
        raise ValueError("operation ID must be 32 lowercase hexadecimal characters")
    if type(payload) is not bytes or not payload or len(payload) > 8192 or b"\0" in payload:
        raise ValueError("synthetic payload must contain 1..8192 non-NUL bytes")
    if (
        type(groups) is not tuple
        or not groups
        or any(g not in GROUPS for g in groups)
        or len(set(groups)) != len(groups)
    ):
        raise ValueError("offer must be an ordered tuple of distinct supported groups")
    # No caller-supplied URL, hostname, proxy or extra flags can escape loopback.
    command = [
        executable,
        "-q",
        "--silent",
        "--show-error",
        "--verbose",
        "--http1.1",
        "--tlsv1.3",
        "--tls-max",
        "1.3",
        "--no-sessionid",
        "--curves",
        ":".join(groups),
        "--ipv4",
        "--noproxy",
        "*",
        "--proto",
        "=https",
        "--resolve",
        f"localhost:{port}:127.0.0.1",
        "--cacert",
        certificate,
        "--connect-timeout",
        "3",
        "--max-time",
        "5",
        "--header",
        "Content-Type: application/json",
        "--header",
        "Expect:",
        "--variable",
        "pqc_payload=" + base64.b64encode(payload).decode("ascii"),
        "--expand-data-raw",
        "{{pqc_payload:64dec}}",
    ]
    if profile != "curl-default-retries":
        command.extend(["--retry", "2", "--retry-delay", "1", "--retry-max-time", "12"])
    if profile == "curl-retry-all-errors":
        command.append("--retry-all-errors")
    command.append(f"https://localhost:{port}/operations/{operation_id}")
    return command


def inventory() -> dict[str, Any]:
    """Run only fixed version queries; store bounded diagnostic text.

    PATH selection is recorded rather than silently replacing an unsuitable
    backend. Success means the version command exited zero, not TLS eligibility.
    Process errors/timeouts remain visible instead of becoming empty successes.
    """
    queries = (
        ("curl", ["--version"]),
        ("openssl", ["version"]),
        ("go", ["version"]),
        ("java", ["-version"]),
        ("node", ["--version"]),
    )
    rows: list[dict[str, Any]] = []
    for name, arguments in queries:
        executable = shutil.which(name)
        row: dict[str, Any] = dict(
            tool=name,
            executable=executable,
            state="missing",
            group_capability="not_probed",
            version_output="",
            error=None,
        )
        if executable:
            try:
                # Probe a locally resolved executable with fixed arguments and no shell.
                result = subprocess.run([executable, *arguments], capture_output=True, timeout=5)  # noqa: S603
                row.update(
                    state="version_observed" if result.returncode == 0 else "probe_failed",
                    returncode=result.returncode,
                    version_output=(result.stdout + b"\n" + result.stderr).decode(
                        "utf-8", "replace"
                    )[:4096],
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                row.update(state="probe_failed", error=str(exc)[:4096])
        rows.append(row)
    return dict(
        schema="client-inventory/v3",
        tools=rows,
        admitted_stacks=[],
        python_executable=sys.executable,
        scope="version commands only; no live TLS capability or retry experiment",
    )


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(inventory(), indent=2))


if __name__ == "__main__":
    main()
