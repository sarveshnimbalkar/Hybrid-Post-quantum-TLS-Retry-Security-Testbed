"""Single-attempt P1 fixtures; no retry controller, faults or backup recovery."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, cast

from .demo import ROOT, make_certificates, runtime_source_paths, write_json
from .operation import Operation
from .policy import (
    AttemptConfigV1,
    OperationContextV1,
    TransportMappingV1,
    canonical_hash,
    make_operation_record,
    make_policy,
    validate_operation,
    validate_registry,
)
from .tls_server import LocalTLSServer
from .toolchain import CURL, OPENSSL

if TYPE_CHECKING:
    from .wire import WireRelay

_Record = dict[str, Any]


def _runtime_provenance(
    *,
    marker_paths: Sequence[Path] = (Path("/.dockerenv"), Path("/run/.containerenv")),
    metadata_output: Path | None = None,
) -> _Record:
    """Measure runtime files; attribute optional host metadata without attesting it."""
    markers = [str(path) for path in marker_paths if path.is_file()]
    metadata_path = os.environ.get("PQC_CONTAINER_METADATA")
    container: _Record = {
        "status": "container-detected"
        if markers
        else "container-declared"
        if metadata_path or os.environ.get("PQC_CONTAINER")
        else "not-container-detected",
        "markers": markers,
        "image_id": None,
        "repo_digests": [],
        "identity_source": "unavailable",
        "metadata_sha256": None,
        "verified": False,
        "limitations": "Marker absence is not proof of native execution; host-supplied image metadata is not attestation or independently bound to this process.",
    }
    if metadata_path:
        try:
            raw = Path(metadata_path).read_bytes()
            records = json.loads(raw)
            if (
                not isinstance(records, list)
                or len(records) != 1
                or not isinstance(records[0], dict)
            ):
                raise ValueError("expected one Docker image inspect record")
            record = records[0]
            image_id, digests = record.get("Id"), record.get("RepoDigests")
            if not isinstance(image_id, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
                raise ValueError("invalid immutable image config ID")
            if not isinstance(digests, list) or not all(
                isinstance(d, str) and re.fullmatch(r".+@sha256:[0-9a-f]{64}", d) for d in digests
            ):
                raise ValueError("invalid repository digests")
            container.update(
                image_id=image_id,
                repo_digests=digests,
                identity_source="host-supplied-json",
                metadata_sha256=hashlib.sha256(raw).hexdigest(),
            )
            if metadata_output is not None:
                # The shared inspect file is replaced by later Make invocations.
                # Preserve the exact measured bytes inside this unique run.
                with Path(metadata_output).open("xb") as snapshot:
                    snapshot.write(raw)
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError("invalid configured container metadata") from exc
    import _ssl

    files = {
        "python": Path(sys.executable).resolve(),
        "python_ssl_module": Path(_ssl.__file__).resolve(),
    }
    measured: dict[str, _Record] = {}
    for name, path in files.items():
        try:
            measured[name] = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "error": None,
            }
        except OSError as exc:
            measured[name] = {"path": str(path), "sha256": None, "error": str(exc)}
    return {
        **measured,
        "container": container,
        "limitations": "File hashes identify measured executables/modules and source files, not all loaded shared libraries or an upstream source release.",
    }


def load_wire_module() -> ModuleType:
    """Return the active observer/relay; archived pilots retain their own copy."""
    from . import wire

    return wire


def _environment(
    curl: Path, openssl: Path, origin: int, *, metadata_output: Path | None = None
) -> _Record:
    binaries = {}
    for name, path, flag in (("curl", curl, "--version"), ("openssl", openssl, "version")):
        # Run the selected local TLS tool with explicit arguments and no shell.
        result = subprocess.run([str(path), flag], capture_output=True, text=True, timeout=5)  # noqa: S603
        result.check_returncode()
        binaries[name] = {
            "path": str(path.resolve()),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "version": result.stdout,
        }
    sources = runtime_source_paths()
    return {
        "binaries": binaries,
        "python_version": sys.version,
        "openssl_version": ssl.OPENSSL_VERSION,
        "source_hashes": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sources
        },
        "monotonic_origin_ns": origin,
        "runtime_provenance": _runtime_provenance(metadata_output=metadata_output),
    }


class FixtureAllocation:
    """Own live listeners and issue one non-serializable, single-use mapping.

    This prevents a caller's JSON route assertion from being accepted as proof
    that the relay actually points to the authorized local target.
    """

    def __init__(
        self,
        output: Path | str,
        *,
        allow_classical: bool = False,
        classical_only: bool = False,
        curl: Path = CURL,
        openssl: Path = OPENSSL,
        operation: Operation | None = None,
        server_factory: Callable[..., LocalTLSServer] = LocalTLSServer,
    ) -> None:
        self.output, self.curl, self.openssl = (
            Path(output).resolve(),
            Path(curl).resolve(),
            Path(openssl).resolve(),
        )
        self.output.mkdir(parents=True, exist_ok=False)
        self.run_id = uuid.uuid4().hex
        self.origin = time.monotonic_ns()
        self.operation = Operation.create() if operation is None else operation
        if not isinstance(self.operation, Operation):
            raise ValueError("fixture operation must be an immutable Operation")
        self.attempt_id = self.operation.operation_id + ":1"
        self.instance_id = uuid.uuid4().hex
        self._used = False
        self._lock = threading.Lock()
        self.server: LocalTLSServer | None = None
        self.relay: WireRelay | None = None
        self.mapping: TransportMappingV1 | None = None
        self.cleanup_ok = True
        self.errors: list[str] = []
        try:
            self.environment = _environment(
                self.curl,
                self.openssl,
                self.origin,
                metadata_output=self.output / "container-image.raw.json",
            )
            setup = self.output / "setup"
            setup.mkdir()
            ca, cert, key = make_certificates(self.openssl, setup)
            self.policy = make_policy(allow_classical=allow_classical)
            self.server = server_factory(
                cert,
                key,
                self.operation,
                classical_only=classical_only,
                capture_plaintext=True,
                attempt_id=self.attempt_id,
                run_id=self.run_id,
            )
            self.endpoint: _Record = {
                "endpoint_id": "primary",
                "priority": 0,
                "role": "primary",
                "hostname": "localhost",
                "address": "127.0.0.1",
                "port": self.server.server_port,
                "ca_path": str(ca.resolve()),
                "ca_sha256": hashlib.sha256(ca.read_bytes()).hexdigest(),
                "data_classes": ["synthetic-v1"],
                "policy_ids": [self.policy["policy_id"]],
            }
            self.registry = validate_registry(
                {"schema": "registry/v1", "revision": 1, "endpoints": [self.endpoint]},
                check_files=True,
            )
            record = make_operation_record(self.operation, self.policy, self.registry, "primary")
            self.context = OperationContextV1(self.operation, record)
            self.server.start()
            self.relay = cast("WireRelay", load_wire_module().WireRelay(self.server.server_port))
            self.relay.start()
            self.mapping = TransportMappingV1(
                self.run_id,
                self.operation.operation_id,
                self.attempt_id,
                "primary",
                "127.0.0.1",
                self.server.server_port,
                "127.0.0.1",
                cast(int, self.relay.port),
                self.instance_id,
                _allocator_capability=self,
            )
            self._registry_hash = canonical_hash(self.registry)
        except BaseException:
            self.close()
            raise

    def _validate_locked(
        self, mapping: TransportMappingV1, context: OperationContextV1, endpoint: Mapping[str, Any]
    ) -> bool:
        if self._used or mapping is not self.mapping or context is not self.context:
            raise ValueError("mapping is not the live unconsumed allocation")
        if canonical_hash(self.registry) != self._registry_hash:
            raise ValueError("registry snapshot changed")
        validate_operation(context.record, self.policy, self.registry)
        if canonical_hash(endpoint) != canonical_hash(self.registry["endpoints"][0]):
            raise ValueError("endpoint differs from frozen registry")
        if (
            not cast(LocalTLSServer, self.server).worker.is_alive()
            or not cast(threading.Thread, cast("WireRelay", self.relay).thread).is_alive()
        ):
            raise ValueError("fixture worker is not live")
        if cast(LocalTLSServer, self.server).socket.getsockname() != (
            mapping.target_address,
            mapping.target_port,
        ):
            raise ValueError("authorized target listener changed")
        if (
            cast(socket.socket, cast("WireRelay", self.relay).listener).getsockname()
            != (mapping.relay_address, mapping.relay_port)
            or cast("WireRelay", self.relay).upstream_port != mapping.target_port
        ):
            raise ValueError("relay listener or upstream changed")
        return True

    def validate(
        self, mapping: TransportMappingV1, context: OperationContextV1, endpoint: Mapping[str, Any]
    ) -> bool:
        with self._lock:
            return self._validate_locked(mapping, context, endpoint)

    def consume(
        self, mapping: TransportMappingV1, context: OperationContextV1, endpoint: Mapping[str, Any]
    ) -> bool:
        with self._lock:
            self._validate_locked(mapping, context, endpoint)
            self._used = True
        return True

    def config(self, groups: Sequence[str] | None = None) -> AttemptConfigV1:
        return AttemptConfigV1(
            self.policy,
            tuple(groups or self.policy["allowed_groups"]),
            self.curl,
            self.output / "attempt-1",
            cast(TransportMappingV1, self.mapping),
        )

    def close(self) -> bool:
        # This P1 fixture owns exactly one attempt. P2 will separate attempt
        # teardown from the operation-owned listener used across retries.
        for resource in (self.relay, self.server):
            if resource is not None:
                try:
                    self.cleanup_ok = resource.close() and self.cleanup_ok
                except Exception as exc:
                    self.cleanup_ok = False
                    self.errors.append(repr(exc))
        return self.cleanup_ok


def _wire_snapshot(allocation: FixtureAllocation) -> _Record:
    observations = []
    for raw in copy.deepcopy(cast("WireRelay", allocation.relay).observations):
        observations.append(
            {
                "connection_id": f"{allocation.run_id}/{allocation.attempt_id}/wire:{raw['connection_id']}",
                "serverhello_seen": raw["serverhello_seen"],
                "group": raw.get("group"),
                "group_id": raw.get("group_id"),
                "hrr": raw["hrr"],
                "hrr_requested_group_id": raw.get("hrr_requested_group_id"),
                "errors": raw["errors"],
                "upstream_local_port": raw["upstream_local_port"],
                "relay_closed": raw.get("relay_closed", False),
            }
        )
    return {
        "observations": observations,
        "complete": allocation.cleanup_ok
        and bool(observations)
        and all(o["relay_closed"] for o in observations),
    }


def collect_bundle(
    allocation: FixtureAllocation,
    raw_client: Mapping[str, Any],
    requested_groups: Sequence[str],
    planned_ns: int,
) -> _Record:
    metadata = raw_client["metadata"]
    ordinal = int(allocation.attempt_id.rsplit(":", 1)[1])
    attempt_dir = f"attempt-{ordinal}"
    log = allocation.output / attempt_dir / "client.stderr.log"
    trace = log.read_text(encoding="utf-8") if log.is_file() else ""
    certificate = (
        "verified"
        if "SSL certificate verified via OpenSSL." in trace
        else "rejected"
        if raw_client["exit_code"] == 60
        else "unknown"
    )
    http_status = metadata.get("http_code")
    client = {
        "started": True,
        "exit_code": raw_client["exit_code"],
        "timed_out": "TimeoutExpired" in raw_client.get("error", "")
        or raw_client["exit_code"] == 28,
        "num_connects": metadata.get("num_connects"),
        "groups": [
            {"x25519": "X25519", "x25519mlkem768": "X25519MLKEM768"}.get(g.casefold(), g)
            for g in raw_client["groups"]
        ],
        "certificate_result": certificate,
        "http_status": http_status if http_status else None,
        "ssl_verify_result": metadata.get("ssl_verify_result"),
        "ack": raw_client["response"],
        "stdout_path": f"{attempt_dir}/client.metadata.log"
        if (allocation.output / attempt_dir / "client.metadata.log").is_file()
        else None,
        "stderr_path": f"{attempt_dir}/client.stderr.log" if log.is_file() else None,
    }
    server, wire = (
        cast(LocalTLSServer, allocation.server).capture_snapshot(),
        _wire_snapshot(allocation),
    )
    # Normalized v1 intentionally has a fixed field set. Retain the producer's
    # extra diagnostics separately, after cleanup and before hashing artifacts.
    write_json(
        allocation.output / f"relay-{ordinal}.raw.json",
        {
            "run_id": allocation.run_id,
            "attempt_id": allocation.attempt_id,
            "observations": copy.deepcopy(cast("WireRelay", allocation.relay).observations),
            "reset_outcomes": copy.deepcopy(getattr(allocation.relay, "reset_outcomes", [])),
        },
    )
    effective_hash = raw_client["effective_config_sha256"]
    journal: list[_Record] = []
    for kind, details, timestamp in (
        (
            "attempt_planned",
            {
                "endpoint_id": allocation.endpoint["endpoint_id"],
                "requested_groups": list(requested_groups),
            },
            planned_ns,
        ),
        ("transfer_started", {"config_sha256": effective_hash}, raw_client["started_monotonic_ns"]),
        (
            "attempt_finished",
            {"execution": "completed" if raw_client["exit_code"] == 0 else "transport_failed"},
            raw_client["finished_monotonic_ns"],
        ),
        (
            "operation_stopped",
            {"reason": "completed" if raw_client["exit_code"] == 0 else "bound"},
            time.monotonic_ns(),
        ),
    ):
        journal.append(
            {
                "seq": len(journal),
                "monotonic_ns": timestamp,
                "attempt_id": allocation.attempt_id,
                "connection_id": None,
                "kind": kind,
                "details": details,
            }
        )
    attempt = {
        "attempt_id": allocation.attempt_id,
        "ordinal": ordinal,
        "endpoint_id": allocation.endpoint["endpoint_id"],
        "requested_groups": list(requested_groups),
        "effective_config_sha256": effective_hash,
        "client": client,
        "server": server,
        "wire": wire,
        "fault": None,
        "capture_complete": server["complete"] and wire["complete"],
        "cleanup_ok": allocation.cleanup_ok,
    }
    # Derived outputs are overwritten as attempts accumulate. Hashing evidence
    # inside itself would leave stale/circular provenance after the next write.
    derived = {
        "evidence.json",
        "verdict.json",
        "report.json",
        "report.html",
        "summary.json",
        "progress.json",
        "results.json",
        "artifact-manifest.json",
    }
    manifest = [
        {
            "path": p.relative_to(allocation.output).as_posix(),
            "state": "present",
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "reason": None,
        }
        for p in sorted(allocation.output.rglob("*"))
        if p.is_file() and not p.name.endswith("-key.pem") and p.name not in derived
    ]
    # Preserve incomplete diagnostics across accumulated attempts. The raw
    # client result retains parsed metadata even when writing its raw log failed.
    for previous in range(1, ordinal + 1):
        directory = allocation.output / f"attempt-{previous}"
        if not directory.is_dir():
            continue
        diagnostics = raw_client if previous == ordinal else {}
        if previous != ordinal:
            # Keep explicit cleanup exception handling for capture lifecycle readability.
            try:  # noqa: SIM105
                diagnostics = json.loads(
                    (allocation.output / f"client-{previous}.json").read_text(encoding="utf-8")
                )
            except (OSError, ValueError):
                pass
        for filename in ("client.metadata.log", "client.stderr.log"):
            path = directory / filename
            errors = [
                error
                for error in diagnostics.get("diagnostic_errors", [])
                if error.startswith(filename + ":")
            ]
            if path.is_file():
                if errors:
                    artifact = next(
                        entry
                        for entry in manifest
                        if entry["path"] == path.relative_to(allocation.output).as_posix()
                    )
                    artifact.update(state="partial", reason="; ".join(errors))
                continue
            manifest.append(
                {
                    "path": path.relative_to(allocation.output).as_posix(),
                    "state": "unavailable",
                    "sha256": None,
                    "reason": "; ".join(errors) or "Client diagnostic log unavailable",
                }
            )
    return {
        "schema": "evidence/v1",
        "run_id": allocation.run_id,
        "operation": dict(allocation.context.record),
        "policy": allocation.policy,
        "registry": allocation.registry,
        "environment": allocation.environment,
        "attempts": [attempt],
        "controller_events": journal,
        "artifact_manifest": manifest,
        "cleanup_ok": allocation.cleanup_ok,
    }


class OperationServices(FixtureAllocation):
    """Stable authorized target listeners with fresh, one-use attempt relays."""

    def __init__(
        self, output: Path | str, *, max_attempts: int = 3, recovery: bool = False, **kwargs: Any
    ) -> None:
        # Reject invalid policy bounds before allocating any socket or key.
        make_policy(
            max_attempts=2 if recovery else max_attempts, mode="recovery" if recovery else "core"
        )
        super().__init__(output, **kwargs)
        try:
            self._initialize_operation(recovery, max_attempts)
        except BaseException:
            self.close()
            raise

    def _initialize_operation(self, recovery: bool, max_attempts: int) -> None:
        for cleanup in (
            cast("WireRelay", self.relay).close,
            cast(LocalTLSServer, self.server).pause_attempt,
        ):
            try:
                self.cleanup_ok = cleanup() and self.cleanup_ok
            except Exception as exc:
                self.cleanup_ok = False
                self.errors.append(repr(exc))
        if not self.cleanup_ok:
            raise ValueError("initial fixture cleanup failed")
        self.primary_server = cast(LocalTLSServer, self.server)
        self.servers = {"primary": cast(LocalTLSServer, self.server)}
        allow = len(self.policy["allowed_groups"]) == 2
        self.policy = make_policy(
            allow_classical=allow,
            max_attempts=2 if recovery else max_attempts,
            mode="recovery" if recovery else "core",
        )
        self.endpoint["policy_ids"] = [self.policy["policy_id"]]
        endpoints = [self.endpoint]
        if recovery:
            setup = self.output / "setup"
            backup = LocalTLSServer(
                setup / "server.pem",
                setup / "server-key.pem",
                self.operation,
                capture_plaintext=True,
                run_id=self.run_id,
            )
            self.servers["backup"] = backup
            target = copy.deepcopy(self.endpoint)
            target.update(endpoint_id="backup", role="backup", priority=1, port=backup.server_port)
            endpoints.append(target)
        self.registry = validate_registry(
            {"schema": "registry/v1", "revision": 1, "endpoints": endpoints}, check_files=True
        )
        self.context = OperationContextV1(
            self.operation,
            make_operation_record(
                self.operation,
                self.policy,
                self.registry,
                "primary",
                ("backup",) if recovery else (),
            ),
        )
        self._registry_hash = canonical_hash(self.registry)
        self._next_ordinal = 1
        self._verified_zero = False
        self._backup_authorized = False

    def begin(self, ordinal: int, endpoint_id: str = "primary", fault: str | None = None) -> None:
        from .fault_proxy import FaultRelay

        if not self.cleanup_ok:
            raise ValueError("previous resource cleanup failed; operation cannot resume")
        if ordinal != self._next_ordinal or ordinal > self.policy["max_attempts"]:
            raise ValueError("attempt order or bound violated")
        if ordinal > 1 and not self._can_resume():
            raise ValueError("previous receipt is positive or uncertain")
        if endpoint_id != "primary" and not self._backup_authorized:
            raise ValueError("backup requires consumed operation-bound approval")
        if self.policy["mode"] == "recovery" and ordinal > 1 and endpoint_id == "primary":
            raise ValueError("recovery permits only the approved backup after primary")
        self.endpoint = next(
            e for e in self.registry["endpoints"] if e["endpoint_id"] == endpoint_id
        )
        self.server = self.servers[endpoint_id]
        self.attempt_id = f"{self.operation.operation_id}:{ordinal}"
        self.server.begin_attempt(self.attempt_id)
        self._used = False
        relay_factory = getattr(self, "relay_factory", FaultRelay)
        self.relay = relay_factory(
            self.server.server_port, attempt_id=self.attempt_id, fault_spec=fault
        )
        self.relay.start()
        self.mapping = TransportMappingV1(
            self.run_id,
            self.operation.operation_id,
            self.attempt_id,
            endpoint_id,
            "127.0.0.1",
            self.server.server_port,
            "127.0.0.1",
            cast(int, self.relay.port),
            self.instance_id,
            _allocator_capability=self,
        )

    def _can_resume(self) -> bool:
        """Production v1 permits continuation only after verified zero receipt."""
        return self._verified_zero

    def config(self, groups: Sequence[str] | None = None) -> AttemptConfigV1:
        ordinal = self.attempt_id.rsplit(":", 1)[1]
        return AttemptConfigV1(
            self.policy,
            tuple(groups or self.policy["allowed_groups"]),
            self.curl,
            self.output / f"attempt-{ordinal}",
            cast(TransportMappingV1, self.mapping),
        )

    def _validate_locked(
        self, mapping: TransportMappingV1, context: OperationContextV1, endpoint: Mapping[str, Any]
    ) -> bool:
        if self._used or mapping is not self.mapping or context is not self.context:
            raise ValueError("foreign or consumed allocation")
        if canonical_hash(self.registry) != self._registry_hash:
            raise ValueError("registry changed")
        validate_operation(context.record, self.policy, self.registry)
        frozen = next(
            e for e in self.registry["endpoints"] if e["endpoint_id"] == mapping.endpoint_id
        )
        if canonical_hash(endpoint) != canonical_hash(frozen):
            raise ValueError("endpoint changed")
        if (
            not cast(LocalTLSServer, self.server).worker.is_alive()
            or not cast(threading.Thread, cast("WireRelay", self.relay).thread).is_alive()
        ):
            raise ValueError("attempt worker is not live")
        if cast(LocalTLSServer, self.server).socket.getsockname() != (
            mapping.target_address,
            mapping.target_port,
        ):
            raise ValueError("target listener changed")
        if (
            cast(socket.socket, cast("WireRelay", self.relay).listener).getsockname()
            != (mapping.relay_address, mapping.relay_port)
            or cast("WireRelay", self.relay).upstream_port != mapping.target_port
        ):
            raise ValueError("relay route changed")
        return True

    def end_attempt(self) -> bool:
        for cleanup in (
            cast("WireRelay", self.relay).close,
            cast(LocalTLSServer, self.server).pause_attempt,
        ):
            try:
                self.cleanup_ok = cleanup() and self.cleanup_ok
            except Exception as exc:
                self.cleanup_ok = False
                self.errors.append(repr(exc))
        self._verified_zero = False
        try:
            snapshot, wire = (
                cast(LocalTLSServer, self.server).capture_snapshot(),
                _wire_snapshot(self),
            )
        except Exception as exc:
            self.cleanup_ok = False
            self.errors.append(repr(exc))
            return False
        events = snapshot["events"]
        accepts = [e for e in events if e["kind"] == "tcp_accept"]
        closes = [e for e in events if e["kind"] == "connection_closed"]
        observations = wire["observations"]
        self._verified_zero = (
            self.cleanup_ok
            and snapshot["complete"]
            and wire["complete"]
            and len(accepts) == len(closes) == len(observations) == 1
            and closes[0]["details"]["capture_started"]
            and closes[0]["details"]["capture_complete"]
            and closes[0]["details"]["plaintext_total"] == 0
            and not any(e["kind"] == "plaintext_read" for e in events)
            and not observations[0]["errors"]
            and observations[0]["upstream_local_port"] == accepts[0]["details"]["peer_port"]
        )
        self._next_ordinal += 1
        return self.cleanup_ok

    def authorize_backup(self, manager: object, approval: _Record) -> None:
        from .recovery import RecoveryManager

        if (
            not isinstance(manager, RecoveryManager)
            or not self._verified_zero
            or self._next_ordinal != 2
        ):
            raise ValueError("backup authorization lacks verified first-attempt zero receipt")
        record = self.context.record
        if any(
            approval.get(key) != record[key]
            for key in ("operation_id", "payload_sha256", "policy_id", "registry_sha256")
        ):
            raise ValueError("approval belongs to another operation")
        endpoint = next(
            e for e in self.registry["endpoints"] if e["endpoint_id"] == approval["endpoint_id"]
        )
        manager.consume(approval, endpoint)
        self._consumed_approval = copy.deepcopy(approval)
        self._backup_authorized = True

    def check_release(self, context: OperationContextV1, endpoint: Mapping[str, Any]) -> None:
        context.validate_payload()
        if canonical_hash(self.registry) != self._registry_hash:
            raise ValueError("registry changed before release")
        if endpoint["role"] == "backup":
            if not self._backup_authorized or not self._verified_zero:
                raise ValueError("backup release lacks zero-receipt consent")
            if time.monotonic_ns() >= self._consumed_approval["expires_monotonic_ns"]:
                raise ValueError("approval expired before process spawn")

    def close(self) -> bool:
        if not hasattr(self, "servers"):
            return super().close()
        for resource in (self.relay, *self.servers.values()):
            if resource is not None:
                try:
                    self.cleanup_ok = resource.close() and self.cleanup_ok
                except Exception as exc:
                    self.cleanup_ok = False
                    self.errors.append(repr(exc))
        return self.cleanup_ok


def run_fixture(
    output: Path | str,
    *,
    allow_classical: bool = False,
    classical_only: bool = False,
    curl: Path = CURL,
    openssl: Path = OPENSSL,
) -> _Record:
    """Persist an actual one-attempt bundle; an exception never becomes PASS."""
    from .client import transfer_attempt
    from .evidence_v1 import assess

    allocation = None
    output = Path(output).resolve()
    try:
        allocation = FixtureAllocation(
            output,
            allow_classical=allow_classical,
            classical_only=classical_only,
            curl=curl,
            openssl=openssl,
        )
        config = allocation.config()
        planned_ns = time.monotonic_ns()
        try:
            raw = transfer_attempt(
                config,
                allocation.context,
                allocation.endpoint,
                allocation.attempt_id,
                config.output_dir,
            )
        finally:
            allocation.close()
        write_json(output / "client-result.json", raw)
        bundle = collect_bundle(allocation, raw, config.requested_groups, planned_ns)
        # Thaw the immutable operation backup list via JSON serialization helper.
        bundle["operation"] = json.loads(json.dumps(bundle["operation"], default=list))
        write_json(output / "evidence.json", bundle)
        verdict = assess(bundle)
        write_json(output / "verdict.json", verdict)
        return {"output": str(output), "verdict": verdict}
    except Exception as exc:
        if allocation is not None:
            allocation.close()
        # Preserve available source snapshots even if bundle normalization fails.
        if output.is_dir():
            error: _Record = {"status": "inconclusive", "error": repr(exc)}
            if allocation is not None:
                for name, source in (("server", allocation.server), ("wire_raw", allocation.relay)):
                    try:
                        error[name] = (
                            None
                            if source is None
                            else cast(LocalTLSServer, source).capture_snapshot()
                            if name == "server"
                            else copy.deepcopy(cast("WireRelay", source).observations)
                        )
                    except Exception as snapshot_error:
                        error[name] = None
                        error.setdefault("diagnostic_errors", []).append(
                            f"{name}: {snapshot_error!r}"
                        )
            write_json(output / "fixture-error.json", error)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-classical", action="store_true")
    parser.add_argument("--classical-only-server", action="store_true")
    args = parser.parse_args()
    output = ROOT / "pqc_model/runs" / ("v1-" + uuid.uuid4().hex)
    result = run_fixture(
        output, allow_classical=args.allow_classical, classical_only=args.classical_only_server
    )
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"]["safety"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
