"""Frozen operation policy and local transport authorization for contract v1.

JSON validators return defensive copies.  Runtime dataclasses freeze their
snapshots; a serialized mapping can never stand in for an allocator capability.
"""

import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import MappingProxyType
from typing import Any, Self, cast

from .operation import Operation

HYBRID_GROUP = "X25519MLKEM768"
CLASSICAL_GROUP = "X25519"
GROUPS = (HYBRID_GROUP, CLASSICAL_GROUP)
_HEX64 = re.compile(r"[0-9a-f]{64}\Z")
_UUID = re.compile(r"[0-9a-f]{32}\Z")
_HOST = re.compile(
    r"(?=.{1,253}\Z)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\Z"
)
_POLICY_FIELDS = {
    "schema",
    "policy_id",
    "allowed_groups",
    "tls_version",
    "require_ca",
    "require_hostname",
    "data_class",
    "max_attempts",
    "mode",
}
_ENDPOINT_FIELDS = {
    "endpoint_id",
    "priority",
    "role",
    "hostname",
    "address",
    "port",
    "ca_path",
    "ca_sha256",
    "data_classes",
    "policy_ids",
}
_OPERATION_FIELDS = {
    "schema",
    "operation_id",
    "payload_sha256",
    "payload_length",
    "policy_id",
    "registry_sha256",
    "primary_id",
    "backup_ids",
}


def _json_copy(value: object, _snapshot: bool = False) -> object:
    """Thaw our immutable snapshots without accepting arbitrary JSON objects."""
    if isinstance(value, Mapping):
        _snapshot = _snapshot or isinstance(value, MappingProxyType)
        if any(not isinstance(key, str) for key in value):
            raise ValueError("JSON object keys must be strings")
        return {key: _json_copy(item, _snapshot) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_copy(item, _snapshot) for item in value]
    # Tuples occur only within snapshots created by _freeze; callers' policy
    # dictionaries still must use JSON lists at their schema boundary.
    if isinstance(value, tuple):
        if not _snapshot:
            raise ValueError("JSON arrays must be lists")
        return [_json_copy(item, _snapshot) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("value is not canonical v1 JSON")


def _freeze(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def canonical_hash(value: object) -> str:
    """SHA-256 of sorted-key compact UTF-8 JSON, without an ASCII escape pass."""
    encoded = json.dumps(
        _json_copy(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _object(value: object, fields: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != fields:
        raise ValueError(f"{label} has missing or unknown fields")
    # The mapping and recursive JSON-key checks above preserve the dynamic schema boundary.
    return cast(dict[str, Any], _json_copy(value))


def _int(value: object, minimum: int, maximum: int, label: str) -> None:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"invalid {label}")


def _string(value: object, label: str) -> None:
    if not isinstance(value, str) or not value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"invalid {label}")


def _hex(value: object, pattern: re.Pattern[str], label: str) -> None:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise ValueError(f"invalid {label}")


def _list(value: object, label: str, *, nonempty: bool = True) -> None:
    if type(value) is not list or (nonempty and not value):
        raise ValueError(f"invalid {label}")
    if any(not isinstance(item, str) for item in value) or len(set(value)) != len(value):
        raise ValueError(f"invalid or duplicate {label}")


def make_policy(
    allow_classical: bool = False, max_attempts: int = 1, mode: str = "core"
) -> dict[str, Any]:
    if type(allow_classical) is not bool:
        raise ValueError("allow_classical must be bool")
    policy: dict[str, Any] = {
        "schema": "policy/v1",
        "allowed_groups": list(GROUPS if allow_classical else GROUPS[:1]),
        "tls_version": "TLSv1.3",
        "require_ca": True,
        "require_hostname": True,
        "data_class": "synthetic-v1",
        "max_attempts": max_attempts,
        "mode": mode,
    }
    policy["policy_id"] = canonical_hash(policy)
    return validate_policy(policy)


def validate_policy(policy: object) -> dict[str, Any]:
    result = _object(policy, _POLICY_FIELDS, "policy/v1")
    if result["schema"] != "policy/v1":
        raise ValueError("unsupported policy schema")
    _list(result["allowed_groups"], "allowed_groups")
    if result["allowed_groups"] not in ([HYBRID_GROUP], list(GROUPS)):
        raise ValueError("policy must be exact strict-v1 or compat-v1")
    if (
        result["tls_version"] != "TLSv1.3"
        or result["require_ca"] is not True
        or result["require_hostname"] is not True
        or result["data_class"] != "synthetic-v1"
    ):
        raise ValueError("policy weakens the fixed v1 security requirements")
    if result["mode"] not in ("core", "recovery"):
        raise ValueError("invalid policy mode")
    _int(result["max_attempts"], 1, 3, "max_attempts")
    if result["mode"] == "recovery" and result["max_attempts"] != 2:
        raise ValueError("recovery requires exactly two attempts")
    _hex(result["policy_id"], _HEX64, "policy_id")
    if result["policy_id"] != canonical_hash({k: v for k, v in result.items() if k != "policy_id"}):
        raise ValueError("policy_id content hash mismatch")
    return result


def _endpoint(endpoint: object, check_files: bool = False) -> dict[str, Any]:
    result = _object(endpoint, _ENDPOINT_FIELDS, "registry endpoint")
    _string(result["endpoint_id"], "endpoint_id")
    _int(result["priority"], 0, 2**63 - 1, "priority")
    if result["role"] not in ("primary", "backup"):
        raise ValueError("invalid endpoint role")
    if not isinstance(result["hostname"], str) or not _HOST.fullmatch(result["hostname"]):
        raise ValueError("hostname must be an exact ASCII DNS name")
    if result["address"] != "127.0.0.1":
        raise ValueError("only literal 127.0.0.1 is authorized")
    _int(result["port"], 1, 65535, "port")
    _string(result["ca_path"], "ca_path")
    if check_files:
        path = Path(result["ca_path"])
        try:
            if not path.is_absolute() or str(path) != str(path.resolve()):
                raise ValueError("ca_path must be absolute and resolved")
        except (OSError, RuntimeError) as exc:
            raise ValueError("cannot resolve ca_path") from exc
    else:
        # Archived evidence can name another host's CA; never resolve it locally.
        raw_path = result["ca_path"]
        windows = PureWindowsPath(raw_path)
        offline_path = windows if windows.drive or "\\" in raw_path else PurePosixPath(raw_path)
        if not offline_path.is_absolute() or ".." in offline_path.parts:
            raise ValueError("ca_path must be absolute without parent traversal")
    _hex(result["ca_sha256"], _HEX64, "ca_sha256")
    _list(result["data_classes"], "data_classes")
    if result["data_classes"] != ["synthetic-v1"]:
        raise ValueError("only synthetic-v1 data is authorized")
    _list(result["policy_ids"], "policy_ids")
    for policy_id in result["policy_ids"]:
        _hex(policy_id, _HEX64, "endpoint policy_id")
    if check_files:
        try:
            if (
                not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != result["ca_sha256"]
            ):
                raise ValueError("CA must be a regular file matching ca_sha256")
        except OSError as exc:
            raise ValueError("CA file is unavailable") from exc
    return result


def validate_registry(registry: object, check_files: bool = False) -> dict[str, Any]:
    """Validate snapshot; offline validation explicitly defers CA existence/hash.

    Live transport must validate/copy/re-hash trust bytes immediately before use;
    a successful offline schema check is never proof of current trust-file bytes.
    """
    if type(check_files) is not bool:
        raise ValueError("check_files must be bool")
    result = _object(registry, {"schema", "revision", "endpoints"}, "registry/v1")
    if result["schema"] != "registry/v1":
        raise ValueError("unsupported registry schema")
    _int(result["revision"], 0, 2**63 - 1, "revision")
    if type(result["endpoints"]) is not list or not result["endpoints"]:
        raise ValueError("registry requires endpoints")
    result["endpoints"] = [_endpoint(endpoint, check_files) for endpoint in result["endpoints"]]
    ids = [endpoint["endpoint_id"] for endpoint in result["endpoints"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate endpoint IDs")
    return result


def _authorized(policy: Mapping[str, Any], endpoint: Mapping[str, Any]) -> None:
    if (
        policy["policy_id"] not in endpoint["policy_ids"]
        or policy["data_class"] not in endpoint["data_classes"]
    ):
        raise ValueError("endpoint does not authorize the original policy/data class")


def validate_attempt(policy: object, endpoint: object, requested_groups: object) -> dict[str, Any]:
    checked_policy = validate_policy(policy)
    checked_endpoint = _endpoint(endpoint)
    _authorized(checked_policy, checked_endpoint)
    if type(requested_groups) not in (tuple, list):
        raise ValueError("requested_groups must be a list or tuple")
    groups = list(cast(list[str] | tuple[str, ...], requested_groups))
    _list(groups, "requested_groups")
    if any(group not in checked_policy["allowed_groups"] for group in groups):
        raise ValueError("requested group is outside the immutable policy")
    if groups != [group for group in checked_policy["allowed_groups"] if group in groups]:
        raise ValueError("requested groups are not in canonical policy order")
    return checked_endpoint


def make_operation_record(
    operation: object, policy: object, registry: object, primary_id: str, backup_ids: object = ()
) -> dict[str, Any]:
    policy = validate_policy(policy)
    registry = validate_registry(registry)
    if not isinstance(operation, Operation) or not isinstance(operation.payload, bytes):
        raise ValueError("operation must be an immutable Operation with bytes payload")
    if type(backup_ids) not in (tuple, list):
        raise ValueError("backup_ids must be a list or tuple")
    record: dict[str, Any] = {
        "schema": "operation/v1",
        "operation_id": operation.operation_id,
        "payload_sha256": hashlib.sha256(operation.payload).hexdigest(),
        "payload_length": len(operation.payload),
        "policy_id": policy["policy_id"],
        "registry_sha256": canonical_hash(registry),
        "primary_id": primary_id,
        "backup_ids": list(cast(list[str] | tuple[str, ...], backup_ids)),
    }
    return validate_operation(record, policy, registry)


def validate_operation(record: object, policy: object, registry: object) -> dict[str, Any]:
    policy = validate_policy(policy)
    registry = validate_registry(registry)
    result = _object(record, _OPERATION_FIELDS, "operation/v1")
    if result["schema"] != "operation/v1":
        raise ValueError("unsupported operation schema")
    _hex(result["operation_id"], _UUID, "operation_id")
    _hex(result["payload_sha256"], _HEX64, "payload_sha256")
    _int(result["payload_length"], 1, 4096, "payload_length")
    if result["policy_id"] != policy["policy_id"]:
        raise ValueError("operation policy binding mismatch")
    if result["registry_sha256"] != canonical_hash(registry):
        raise ValueError("operation registry binding mismatch")
    _string(result["primary_id"], "primary_id")
    _list(result["backup_ids"], "backup_ids", nonempty=False)
    if result["primary_id"] in result["backup_ids"]:
        raise ValueError("primary cannot also be backup")
    if policy["mode"] == "core" and result["backup_ids"]:
        raise ValueError("core operations use only the primary endpoint")
    if policy["mode"] == "recovery" and len(result["backup_ids"]) != 1:
        raise ValueError("recovery requires one backup endpoint")
    endpoints = {endpoint["endpoint_id"]: endpoint for endpoint in registry["endpoints"]}
    for endpoint_id, role in [
        (result["primary_id"], "primary"),
        *[(eid, "backup") for eid in result["backup_ids"]],
    ]:
        endpoint = endpoints.get(endpoint_id)
        if endpoint is None or endpoint["role"] != role:
            raise ValueError("operation endpoint reference/role mismatch")
        _authorized(policy, endpoint)
    return result


@dataclass(frozen=True)
class OperationContextV1:
    payload_operation: Operation
    record: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not isinstance(self.payload_operation, Operation):
            raise ValueError("payload_operation must be the immutable Operation type")
        record = _object(self.record, _OPERATION_FIELDS, "operation/v1")
        _hex(record["policy_id"], _HEX64, "policy_id")
        _hex(record["registry_sha256"], _HEX64, "registry_sha256")
        _string(record["primary_id"], "primary_id")
        _list(record["backup_ids"], "backup_ids", nonempty=False)
        if record["primary_id"] in record["backup_ids"]:
            raise ValueError("primary cannot also be backup")
        object.__setattr__(self, "record", _freeze(record))
        self.validate_payload()

    def validate_payload(self) -> bytes:
        operation = self.payload_operation
        payload = getattr(operation, "payload", None)
        if (
            not isinstance(payload, bytes)
            or getattr(operation, "operation_id", None) != self.record["operation_id"]
            or len(payload) != self.record["payload_length"]
            or hashlib.sha256(payload).hexdigest() != self.record["payload_sha256"]
        ):
            raise ValueError("operation context payload/identity binding mismatch")
        _hex(self.record["operation_id"], _UUID, "operation_id")
        _int(self.record["payload_length"], 1, 4096, "payload_length")
        if self.record["schema"] != "operation/v1":
            raise ValueError("unsupported operation context schema")
        return payload


@dataclass(frozen=True)
class TransportMappingV1:
    run_id: str
    operation_id: str
    attempt_id: str
    endpoint_id: str
    target_address: str
    target_port: int
    relay_address: str
    relay_port: int
    fixture_instance_id: str
    _allocator_capability: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        for name in ("run_id", "endpoint_id", "fixture_instance_id"):
            _string(getattr(self, name), name)
        _hex(self.operation_id, _UUID, "mapping operation_id")
        if not isinstance(self.attempt_id, str) or not re.fullmatch(
            re.escape(self.operation_id) + r":[1-3]", self.attempt_id
        ):
            raise ValueError("mapping attempt_id must bind a v1 ordinal")
        if self.target_address != "127.0.0.1" or self.relay_address != "127.0.0.1":
            raise ValueError("mapping addresses must be literal loopback")
        _int(self.target_port, 1, 65535, "target_port")
        _int(self.relay_port, 1, 65535, "relay_port")

    def as_record(self) -> dict[str, Any]:
        return {
            name: getattr(self, name)
            for name in self.__dataclass_fields__
            if not name.startswith("_")
        }

    def validate(self, operation_context: object, endpoint: object) -> Self:
        if not isinstance(operation_context, OperationContextV1):
            raise ValueError("mapping requires OperationContextV1")
        operation_context.validate_payload()
        endpoint = _endpoint(endpoint)
        if (
            self.operation_id != operation_context.record["operation_id"]
            or self.endpoint_id != endpoint["endpoint_id"]
            or (self.target_address, self.target_port) != (endpoint["address"], endpoint["port"])
        ):
            raise ValueError("transport mapping operation/endpoint binding mismatch")
        method = getattr(self._allocator_capability, "validate", None)
        if not callable(method):
            raise ValueError("transport mapping lacks in-process allocator capability")
        # The fixture verifies actual listener identity/getsockname, upstream,
        # frozen registry and policy. No JSON assertion can supply these facts.
        if method(self, operation_context, endpoint) is False:
            raise ValueError("allocator rejected transport mapping")
        return self

    def consume(self, operation_context: object, endpoint: object) -> Self:
        self.validate(operation_context, endpoint)
        method = getattr(self._allocator_capability, "consume", None)
        if not callable(method):
            raise ValueError("transport mapping lacks one-use allocator capability")
        if method(self, operation_context, endpoint) is False:
            raise ValueError("allocator rejected mapping consumption")
        return self


@dataclass(frozen=True)
class AttemptConfigV1:
    policy: Mapping[str, Any]
    requested_groups: tuple[str, ...]
    curl_path: Path
    output_dir: Path
    mapping: TransportMappingV1

    def __post_init__(self) -> None:
        policy = validate_policy(self.policy)
        if type(self.requested_groups) is not tuple:
            raise ValueError("AttemptConfigV1 requested_groups must be tuple")
        _list(list(self.requested_groups), "requested_groups")
        if any(group not in GROUPS for group in self.requested_groups):
            raise ValueError("unknown requested group")
        if list(self.requested_groups) != [
            group for group in GROUPS if group in self.requested_groups
        ]:
            raise ValueError("requested groups must use canonical order")
        # Guard membership is checked at invocation, allowing the explicitly
        # seeded experimental arm to preserve the original strict policy.
        object.__setattr__(self, "policy", _freeze(policy))
        for name in ("curl_path", "output_dir"):
            path = getattr(self, name)
            if not isinstance(path, Path) or not path.is_absolute():
                raise ValueError(f"{name} must be an absolute Path")
        if not isinstance(self.mapping, TransportMappingV1):
            raise ValueError("mapping must be TransportMappingV1")
        if int(self.mapping.attempt_id.rsplit(":", 1)[1]) > policy["max_attempts"]:
            raise ValueError("attempt ordinal exceeds the immutable policy bound")
