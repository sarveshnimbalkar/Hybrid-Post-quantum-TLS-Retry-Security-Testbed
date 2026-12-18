"""Run one curl transfer with certificate checks and no application retries."""

from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import re
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .operation import Operation

_Record = dict[str, Any]


def _text(value: object) -> str:
    """TimeoutExpired may contain bytes even when a caller requested text."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def transfer(
    curl: pathlib.Path | str,
    port: int,
    ca_cert: pathlib.Path | str,
    operation: Operation,
    output: pathlib.Path,
    hostname: str = "localhost",
) -> _Record:
    """Legacy M1 API stays strict; callers cannot add classical fallback flags."""
    return _transfer(curl, port, ca_cert, operation, output, hostname, "X25519MLKEM768")


def _render_config(command: Sequence[str]) -> str:
    options = command[2:]
    flags = {
        "--silent",
        "--show-error",
        "--verbose",
        "--http1.1",
        "--tlsv1.3",
        "--no-sessionid",
        "--ipv4",
    }
    lines = []
    index = 0
    while index < len(options):
        option = options[index]
        if option.startswith("https://"):
            name, value = "url", option
            index += 1
        elif option in flags:
            lines.append(option[2:])
            index += 1
            continue
        else:
            name, value = option[2:], options[index + 1]
            index += 2
        if any(c in value for c in "\r\n\0"):
            raise ValueError("curl config value contains a forbidden control character")
        lines.append(name + " = " + json.dumps(value, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def _transfer(
    curl: pathlib.Path | str,
    port: int,
    ca_cert: pathlib.Path | str,
    operation: Operation,
    output: pathlib.Path,
    hostname: str,
    groups: str,
    connect_to: str | None = None,
    pre_spawn: Callable[[], object] | None = None,
) -> _Record:
    # Curl's variable expansion is length-safe for non-NUL data. Reject its
    # unsupported NUL case before spawning rather than silently truncating it.
    if b"\0" in operation.payload:
        raise ValueError("this curl adapter supports non-NUL synthetic payload bytes only")
    payload_path = output / "request.json"
    response_path = output / "response.json"
    payload_path.write_bytes(operation.payload)
    command = [
        str(curl),
        "-q",
        "--silent",
        "--show-error",
        "--verbose",
        "--http1.1",
        "--tlsv1.3",
        "--tls-max",
        "1.3",
        "--curves",
        groups,
        "--no-sessionid",
        "--noproxy",
        "*",
        "--ipv4",
        "--proto",
        "=https",
        "--resolve",
        f"{hostname}:{port}:127.0.0.1",
        "--cacert",
        pathlib.Path(ca_cert).as_posix(),
        "--connect-timeout",
        "3",
        "--max-time",
        "5",
        "--retry",
        "0",
        "--header",
        "Content-Type: application/json",
        "--header",
        "Expect:",
        "--variable",
        "pqc_payload=" + base64.b64encode(operation.payload).decode("ascii"),
        "--expand-data-raw",
        "{{pqc_payload:64dec}}",
        "--output",
        response_path.as_posix(),
        "--write-out",
        "%{json}",
        f"https://{hostname}:{port}/operations/{operation.operation_id}",
    ]
    if connect_to is not None:
        index = command.index("--resolve")
        command[index : index + 2] = ["--connect-to", connect_to]
    # Argument lists avoid shell interpretation. -q must be the first curl option
    # so a user's .curlrc cannot silently disable certificate checks or add retries.
    # The body travels in this owned config through stdin; request.json is only
    # an audit copy. data-raw prevents a decoded leading @ from opening a file.
    # Native Windows Python and MSYS curl disagree about command-line quoting
    # for spaces and braces. A config on stdin bypasses that boundary entirely.
    # JSON string escaping matches curl config escaping for our option values;
    # reject line breaks to keep every value within its own config entry.
    config = _render_config(command)
    command = [str(curl), "-q", "--config", "-"]
    (output / "client.config").write_text(config, encoding="utf-8")
    # Bytes preserve LF on Windows; text-mode stdin would translate it to CRLF,
    # which this MSYS build reads as part of a bare config option's name.
    error = None
    exit_code = None
    stdout = stderr = ""
    started_ns = time.monotonic_ns()
    try:
        if pre_spawn is not None:
            pre_spawn()
        # subprocess.run kills and drains its child on timeout. Preserve the
        # drained partial output: a timeout does not establish zero delivery.
        # Run the selected local TLS tool with explicit arguments and no shell.
        result = subprocess.run(  # noqa: S603
            command, input=config.encode("utf-8"), capture_output=True, timeout=8
        )
        exit_code = result.returncode
        stdout, stderr = _text(result.stdout), _text(result.stderr)
    except subprocess.TimeoutExpired as exc:
        error = repr(exc)
        stdout, stderr = _text(exc.stdout), _text(exc.stderr)
    except OSError as exc:
        error = repr(exc)
    diagnostic_errors = []
    # Try each log independently: failure writing one must not discard the other.
    for name, content in (("client.stderr.log", stderr), ("client.metadata.log", stdout)):
        try:
            (output / name).write_text(content, encoding="utf-8")
        except OSError as exc:
            diagnostic_errors.append(f"{name}: {exc!r}")
    try:
        metadata = json.loads(stdout)
        if not isinstance(metadata, dict):
            metadata = {}
    except (ValueError, TypeError):
        metadata = {}
    try:
        response = json.loads(response_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        response = None
    observed_groups = re.findall(
        r"^\* SSL connection using TLSv1\.3 / [^/]+ / ([^/\s]+)", stderr, re.MULTILINE
    )
    record = {
        "command": command,
        "exit_code": exit_code,
        "metadata": metadata,
        "groups": observed_groups,
        "response": response,
        "diagnostic_errors": diagnostic_errors,
        "started_monotonic_ns": started_ns,
        "finished_monotonic_ns": time.monotonic_ns(),
    }
    if error is not None:
        record["error"] = error
    if diagnostic_errors:
        record.setdefault("error", "Client diagnostic persistence incomplete")
    return record


def transfer_attempt(
    config: object,
    operation: object,
    endpoint: Mapping[str, Any],
    attempt_id: str,
    output: pathlib.Path | str,
) -> _Record:
    """Validate the operation and consume a fixture-issued route before sending.

    No probe connection is created: curl performs its certificate and group
    checks on the very connection carrying this request. Wire evidence audits
    the result later and is never treated as an application release callback.
    """
    return _attempt(config, operation, endpoint, attempt_id, output, seeded=False)


def transfer_seeded_attempt(
    config: object,
    operation: object,
    endpoint: Mapping[str, Any],
    attempt_id: str,
    output: pathlib.Path | str,
) -> _Record:
    """Explicit experimental unsafe-group control; never used for real recovery."""
    return _attempt(config, operation, endpoint, attempt_id, output, seeded=True)


def _attempt(
    config: object,
    operation: object,
    endpoint: Mapping[str, Any],
    attempt_id: str,
    output: pathlib.Path | str,
    *,
    seeded: bool,
) -> _Record:
    from .policy import (
        AttemptConfigV1,
        OperationContextV1,
        canonical_hash,
        validate_attempt,
        validate_policy,
    )

    if not isinstance(config, AttemptConfigV1) or not isinstance(operation, OperationContextV1):
        raise ValueError("typed v1 configuration and operation context required")
    output = pathlib.Path(output).resolve()
    if output != pathlib.Path(config.output_dir).resolve():
        raise ValueError("output argument differs from immutable configuration")
    policy = validate_policy(config.policy)
    offered = getattr(config, "offered_groups", config.requested_groups)
    if (
        type(offered) is not tuple
        or len(offered) != len(config.requested_groups)
        or set(offered) != set(config.requested_groups)
    ):
        raise ValueError("offer order must be a permutation of authorized requested groups")
    if seeded and policy["mode"] == "recovery":
        raise ValueError("seeded unsafe transport is forbidden for recovery operations")
    if operation.record["policy_id"] != policy["policy_id"]:
        raise ValueError("operation policy binding changed")
    if attempt_id != config.mapping.attempt_id:
        raise ValueError("attempt mapping mismatch")
    payload = operation.validate_payload()
    if b"\0" in payload:
        raise ValueError("this curl adapter supports non-NUL synthetic payload bytes only")
    validate_attempt(
        policy, endpoint, tuple(policy["allowed_groups"]) if seeded else config.requested_groups
    )
    config.mapping.validate(operation, endpoint)
    # An allocation is single-use even if preparation/spawn subsequently fails.
    config.mapping.consume(operation, endpoint)
    trust_path = pathlib.Path(endpoint["ca_path"])
    if not trust_path.is_file():
        raise ValueError("trust anchor must be a regular file")
    trust_bytes = trust_path.read_bytes()
    if hashlib.sha256(trust_bytes).hexdigest() != endpoint["ca_sha256"]:
        raise ValueError("trust file changed after registry freeze")
    output.mkdir(parents=True, exist_ok=False)
    trusted_copy = output / "attempt-ca.pem"
    with trusted_copy.open("xb") as stream:
        stream.write(trust_bytes)
    # Run the selected local TLS tool with explicit arguments and no shell.
    version = subprocess.run(  # noqa: S603
        [str(config.curl_path), "--version"], capture_output=True, text=True, timeout=5
    )
    if version.returncode != 0 or "OpenSSL/" not in version.stdout:
        raise ValueError("OpenSSL-backed curl is required for this v1 adapter")
    release = re.match(r"curl (\d+)\.(\d+)\.(\d+)", version.stdout)
    if release is None or tuple(map(int, release.groups())) < (8, 13, 0):
        raise ValueError("curl 8.13.0 or newer is required for owned payload expansion")
    mapping = config.mapping.as_record()
    effective: _Record = {
        "policy": policy,
        "groups": list(config.requested_groups),
        "endpoint": dict(endpoint),
        "mapping": mapping,
        "trust_sha256": hashlib.sha256(trust_bytes).hexdigest(),
        "curl_sha256": hashlib.sha256(pathlib.Path(config.curl_path).read_bytes()).hexdigest(),
        "flags": "v1-tls13-http11-no-retry-no-redirect-no-proxy-no-resumption-3s-5s-8s",
    }
    if hasattr(config, "offered_groups"):
        effective["offered_groups"] = list(offered)
    if hashlib.sha256(trusted_copy.read_bytes()).hexdigest() != endpoint["ca_sha256"]:
        raise ValueError("attempt trust copy changed before invocation")
    # Retain the hash input, including the allocator-issued route. A digest
    # alone would not let another reader reconstruct which config it identifies.
    (output / "effective-config.json").write_text(json.dumps(effective, indent=2), encoding="utf-8")
    release_gate = getattr(config.mapping._allocator_capability, "check_release", None)
    record = _transfer(
        config.curl_path,
        endpoint["port"],
        trusted_copy,
        operation.payload_operation,
        output,
        endpoint["hostname"],
        ":".join(offered),
        f"{endpoint['hostname']}:{endpoint['port']}:127.0.0.1:{mapping['relay_port']}",
        (lambda: release_gate(operation, endpoint)) if release_gate else None,
    )
    record["effective_config_sha256"] = canonical_hash(effective)
    record["seeded_control"] = seeded
    return record
