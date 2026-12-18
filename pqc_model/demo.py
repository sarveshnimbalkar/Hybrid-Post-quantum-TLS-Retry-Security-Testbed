"""Milestone 1 entry point: real local hybrid TLS, receipt, and acknowledgement."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pathlib
import ssl
import subprocess
import sys
import uuid
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from .wire import WireRelay

from .client import transfer
from .operation import Operation
from .tls_server import LocalTLSServer

_Record = dict[str, Any]

ROOT = pathlib.Path(__file__).resolve().parent.parent


def write_json(path: pathlib.Path, value: object) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temporary.replace(path)


def make_certificates(
    openssl: pathlib.Path, output: pathlib.Path
) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """Create an isolated local CA and a separate localhost leaf certificate.

    Trust is supplied per curl invocation. Nothing is installed in the OS store.
    Keys are disposable test material, never production credentials.
    """
    ca, ca_key = output / "ca.pem", output / "ca-key.pem"
    cert, key, csr = output / "server.pem", output / "server-key.pem", output / "server.csr"
    extensions = output / "server.ext"
    extensions.write_text(
        "subjectAltName=DNS:localhost\nbasicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n",
        encoding="ascii",
    )
    commands = [
        [
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-noenc",
            "-sha256",
            "-keyout",
            str(ca_key),
            "-out",
            str(ca),
            "-days",
            "1",
            "-subj",
            "/CN=Milestone1 Local CA",
            "-addext",
            "basicConstraints=critical,CA:TRUE",
            "-addext",
            "keyUsage=critical,keyCertSign,cRLSign",
        ],
        [
            "req",
            "-new",
            "-newkey",
            "rsa:2048",
            "-noenc",
            "-sha256",
            "-keyout",
            str(key),
            "-out",
            str(csr),
            "-subj",
            "/CN=localhost",
        ],
        [
            "x509",
            "-req",
            "-in",
            str(csr),
            "-CA",
            str(ca),
            "-CAkey",
            str(ca_key),
            "-set_serial",
            "0x" + uuid.uuid4().hex,
            "-out",
            str(cert),
            "-days",
            "1",
            "-sha256",
            "-extfile",
            str(extensions),
        ],
    ]
    for index, command in enumerate(commands):
        # Run the selected local TLS tool with explicit arguments and no shell.
        result = subprocess.run(  # noqa: S603
            [str(openssl), *command], capture_output=True, text=True, timeout=15
        )
        (output / f"certificate-{index}.log").write_text(result.stderr, encoding="utf-8")
        result.check_returncode()
    return ca, cert, key


def load_relay() -> type[WireRelay]:
    from .wire import WireRelay

    return WireRelay


def runtime_source_paths() -> list[pathlib.Path]:
    """Measure active package code and the implementation behind recovery's shim."""
    return (
        list((ROOT / "pqc_model").glob("*.py"))
        + list((ROOT / "contrib").glob("*.py"))
        + list((ROOT / "contrib/recovery").glob("*.py"))
    )


def _assess(
    operation: Operation,
    client: Mapping[str, Any],
    events: Sequence[Mapping[str, Any]],
    wire: Sequence[Mapping[str, Any]],
    cleanup_ok: bool,
) -> _Record:
    """Check the positive demonstration; a failed check is NOT a discovered attack."""
    accepts = [e for e in events if e["event"] == "tcp_accept"]
    handshakes = [e for e in events if e["event"] == "handshake_complete"]
    receipts = [e for e in events if e["event"] == "body_received"]
    accepted = [e for e in events if e["event"] == "request_accepted"]
    metadata = client.get("metadata", {})
    return {
        "client_succeeded": client.get("exit_code") == 0,
        "http_200": metadata.get("http_code") == 200,
        # Verification result 0 alone is insufficient: pair it with a successful
        # transfer and an exact acknowledgement from this operation.
        "certificate_verified": client.get("exit_code") == 0
        and metadata.get("ssl_verify_result") == 0,
        "one_connection": len(accepts) == 1 and metadata.get("num_connects") == 1,
        "fresh_tls13": len(handshakes) == 1
        and handshakes[0]["tls_version"] == "TLSv1.3"
        and handshakes[0]["session_reused"] is False,
        "client_hybrid_group": client.get("groups") == ["X25519MLKEM768"],
        "wire_hybrid_group": len(wire) == 1
        and wire[0].get("serverhello_seen") is True
        and wire[0].get("group") == "X25519MLKEM768"
        and wire[0].get("relay_closed") is True
        and wire[0].get("errors") == [],
        "wire_server_link": len(wire) == len(accepts) == 1
        and isinstance(accepts[0].get("peer_port"), int)
        and wire[0].get("upstream_local_port") == accepts[0]["peer_port"],
        "exact_body_receipt": len(receipts) == 1
        and receipts[0]["byte_count"] == len(operation.payload)
        and receipts[0]["payload_sha256"] == operation.payload_sha256,
        "operation_accepted": len(accepted) == 1
        and {k: accepted[0][k] for k in operation.acknowledgement} == operation.acknowledgement,
        "matching_acknowledgement": client.get("response") == operation.acknowledgement,
        "response_written": sum(e["event"] == "response_written" for e in events) == 1,
        "no_server_errors": not any(
            e["event"] in ("handler_error", "handshake_failed") for e in events
        ),
        "ordered_server_events": [e["event"] for e in events]
        == [
            "tcp_accept",
            "handshake_complete",
            "body_received",
            "request_accepted",
            "response_written",
        ],
        "cleanup_completed": cleanup_ok,
    }


def assess(
    operation: Operation,
    client: Mapping[str, Any] | None,
    events: Sequence[Mapping[str, Any]] | None,
    wire: Sequence[Mapping[str, Any]] | None,
    cleanup_ok: bool,
) -> _Record:
    """Malformed or absent evidence must never produce a successful assessment."""
    try:
        return _assess(
            operation,
            cast(Mapping[str, Any], client),
            cast(Sequence[Mapping[str, Any]], events),
            cast(Sequence[Mapping[str, Any]], wire),
            cleanup_ok,
        )
    except (KeyError, TypeError, AttributeError, IndexError):
        return {"evidence_well_formed": False}


def run(curl: pathlib.Path, openssl: pathlib.Path, output_root: pathlib.Path | str) -> int:
    output = pathlib.Path(output_root).resolve() / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "result.json", {"status": "running"})
    server: LocalTLSServer | None = None
    relay: WireRelay | None = None
    client: _Record | None = None
    cleanup_ok = True
    result: _Record = {
        "status": "inconclusive",
        "scope": "one serial fresh localhost hybrid TLS request",
    }
    try:
        from .fixtures_v1 import _runtime_provenance

        runtime_provenance = _runtime_provenance(
            metadata_output=output / "container-image.raw.json"
        )
        operation = Operation.create()
        versions = {}
        for name, binary, flag in (("curl", curl, "--version"), ("openssl", openssl, "version")):
            # Run the selected local TLS tool with explicit arguments and no shell.
            version = subprocess.run([str(binary), flag], capture_output=True, text=True, timeout=5)  # noqa: S603
            version.check_returncode()
            versions[name] = {
                "path": str(pathlib.Path(binary).resolve()),
                "version": version.stdout,
                "binary_sha256": hashlib.sha256(pathlib.Path(binary).read_bytes()).hexdigest(),
            }
        if "OpenSSL/" not in versions["curl"]["version"]:
            raise RuntimeError(
                "This adapter requires an OpenSSL-backed curl; backend not confirmed"
            )
        sources = runtime_source_paths()
        hashes = {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sources
        }
        result.update(
            operation_id=operation.operation_id,
            payload_sha256=operation.payload_sha256,
            environment={
                **versions,
                "python": sys.version,
                "python_executable": sys.executable,
                "server_openssl": ssl.OPENSSL_VERSION,
                "runtime_provenance": runtime_provenance,
            },
            source_sha256=hashes,
        )
        ca, cert, key = make_certificates(openssl, output)
        server = LocalTLSServer(cert, key, operation)
        server.start()
        relay = load_relay()(server.server_port)
        relay.start()
        client = transfer(curl, cast(int, relay.port), ca, operation, output)
        if client.get("error"):
            result["error"] = client["error"]
    except Exception as exc:
        result["error"] = repr(exc)
    finally:
        # Close the relay first so EOF reaches the server before its worker is
        # joined. Every worker must stop before evidence is assessed.
        for resource in (relay, server):
            if resource is not None:
                try:
                    cleanup_ok = resource.close() and cleanup_ok
                except Exception as exc:
                    cleanup_ok = False
                    result.setdefault("cleanup_errors", []).append(repr(exc))
    # Collect each available source AFTER cleanup, even when transfer or another
    # snapshot failed. None means unavailable; [] means an observed empty stream.
    # Neither is automatically evidence that no application byte was delivered.
    events: list[_Record] | None = None
    wire: list[_Record] | None = None
    if server is not None:
        try:
            events = server.snapshot()
        except Exception as exc:
            result.setdefault("diagnostic_errors", []).append(f"server snapshot: {exc!r}")
            result.setdefault("error", "Server evidence unavailable")
    if relay is not None:
        try:
            wire = copy.deepcopy(relay.observations)
        except Exception as exc:
            result.setdefault("diagnostic_errors", []).append(f"wire snapshot: {exc!r}")
            result.setdefault("error", "Wire evidence unavailable")
    availability = {
        "client": client is not None,
        "server": events is not None,
        "wire": wire is not None,
    }
    result.update(
        client=client,
        server_events=events,
        wire=wire,
        evidence_availability=availability,
        missing_evidence=[name for name, available in availability.items() if not available],
    )
    if "error" not in result:
        try:
            checks = assess(operation, client, events, wire, cleanup_ok)
            checks["source_unchanged"] = all(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
                for name, digest in hashes.items()
            )
            result.update(
                status="passed" if all(checks.values()) else "inconclusive", checks=checks
            )
        except Exception as exc:
            # An assessment/provenance error must not suppress captured evidence.
            result["error"] = f"Assessment failed: {exc!r}"
    result["cleanup_ok"] = cleanup_ok
    write_json(output / "result.json", result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "result": str(output / "result.json"),
                "failed_checks": [k for k, v in result.get("checks", {}).items() if not v],
                "error": result.get("error"),
            },
            indent=2,
        )
    )
    return 0 if result["status"] == "passed" else 1


def main() -> int:
    from .toolchain import CURL, OPENSSL

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--curl", type=pathlib.Path, default=CURL)
    parser.add_argument("--openssl", type=pathlib.Path, default=OPENSSL)
    parser.add_argument("--output-root", type=pathlib.Path, default=ROOT / "pqc_model/runs")
    args = parser.parse_args()
    return run(args.curl, args.openssl, args.output_root)


if __name__ == "__main__":
    raise SystemExit(main())
