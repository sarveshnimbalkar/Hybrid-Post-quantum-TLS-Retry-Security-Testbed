"""Local, one-use recovery consent. This module never sends a request.

Challenge dictionaries use decision=pending; only decided approval records use
the contract's approved/rejected/expired/invalid decision vocabulary.
"""

import copy
import queue
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any, cast

from pqc_model import policy as policy_module

TTL_NS = 60_000_000_000
_Record = dict[str, Any]


def _same(left: object, right: object) -> bool:
    # Python equality aliases bool/int and int/float; JSON binding must not.
    try:
        return policy_module.canonical_hash(left) == policy_module.canonical_hash(right)
    except (ValueError, TypeError):
        return False


class RecoveryManager:
    def __init__(
        self,
        policy: object,
        registry: object,
        operation_record: object,
        clock: Callable[[], int] = time.monotonic_ns,
        *,
        check_files: bool = True,
    ) -> None:
        self._policy = policy_module.validate_policy(policy)
        self._registry = policy_module.validate_registry(registry, check_files=check_files)
        self._operation = policy_module.validate_operation(
            operation_record, self._policy, self._registry
        )
        if self._policy["mode"] != "recovery":
            raise ValueError("recovery requires a recovery policy")
        self._clock = clock
        self._check_files = check_files
        self._last_time: int | None = None
        self._lock = threading.Lock()
        self._challenge: _Record | None = None
        self._approval: _Record | None = None
        self._used = False
        self.last_decision: str | None = None

    def _now(self) -> int:
        now = self._clock()
        if (
            type(now) is not int
            or now < 0
            or (self._last_time is not None and now < self._last_time)
        ):
            self._used = True
            raise ValueError("invalid or rolled-back monotonic clock")
        self._last_time = now
        return now

    def select_backup(self) -> _Record | None:
        """Return the first original-operation-authorized candidate, or None."""
        registry = policy_module.validate_registry(self._registry, check_files=self._check_files)
        candidates = [
            e
            for e in registry["endpoints"]
            if e["role"] == "backup"
            and e["endpoint_id"] in self._operation["backup_ids"]
            and self._policy["policy_id"] in e["policy_ids"]
            and self._policy["data_class"] in e["data_classes"]
        ]
        return cast(
            _Record | None,
            (
                copy.deepcopy(min(candidates, key=lambda e: (e["priority"], e["endpoint_id"])))
                if candidates
                else None
            ),
        )

    def challenge(self, endpoint: object) -> _Record:
        with self._lock:
            if self._challenge is not None or self._used:
                raise ValueError("only one recovery challenge is permitted")
            candidate = self.select_backup()
            if candidate is None or not _same(endpoint, candidate):
                raise ValueError("endpoint is not the selected authorized backup")
            now = self._now()
            self._challenge = dict(
                schema="approval/v1",
                nonce=secrets.token_hex(16),
                operation_id=self._operation["operation_id"],
                payload_sha256=self._operation["payload_sha256"],
                endpoint_id=candidate["endpoint_id"],
                policy_id=self._policy["policy_id"],
                registry_sha256=self._operation["registry_sha256"],
                issued_monotonic_ns=now,
                expires_monotonic_ns=now + TTL_NS,
                decision="pending",
            )
            return copy.deepcopy(self._challenge)

    def approve(self, challenge: object, response: object) -> _Record | None:
        with self._lock:
            if self._used or self._approval is not None or self.last_decision is not None:
                self.last_decision = "invalid"
                return None
            try:
                now = self._now()
            except ValueError:
                self.last_decision = "invalid"
                return None
            if self._challenge is None or not _same(challenge, self._challenge):
                decision = "invalid"
            elif now >= self._challenge["expires_monotonic_ns"]:
                decision = "expired"
            elif response == "approve " + self._challenge["nonce"]:
                decision = "approved"
            elif response is None or response == "reject" or response == "":
                decision = "rejected"
            else:
                decision = "invalid"
            self.last_decision = decision
            if decision != "approved":
                self._used = True
                return None
            self._approval = {**cast(_Record, self._challenge), "decision": "approved"}
            return copy.deepcopy(self._approval)

    def consume(self, approval: object, endpoint: object) -> bool:
        """Atomically burn consent before transport; any mismatch cancels it."""
        with self._lock:
            if self._used:
                raise ValueError("approval already consumed or cancelled")
            self._used = True
            now = self._now()
            if self._approval is None or not _same(approval, self._approval):
                raise ValueError("foreign or modified approval")
            if now >= self._approval["expires_monotonic_ns"]:
                raise ValueError("approval expired")
            if not _same(endpoint, self.select_backup()):
                raise ValueError("backup binding mismatch")
            policy_module.validate_operation(self._operation, self._policy, self._registry)
            return True


class CLIApprovalProvider:
    """One bounded prompt. A stalled input reader is a daemon, never a join gate."""

    def __init__(
        self,
        input_fn: Callable[[], str | None] = input,
        output_fn: Callable[[str], object] = print,
        clock: Callable[[], int] = time.monotonic_ns,
        *,
        endpoint: _Record | None = None,
    ) -> None:
        self.input_fn, self.output_fn, self.clock = input_fn, output_fn, clock
        self.endpoint = copy.deepcopy(endpoint)

    def request(self, challenge: Mapping[str, Any], deadline: int) -> str | None:
        if self.endpoint is not None:
            if self.endpoint["endpoint_id"] != challenge["endpoint_id"]:
                return None
            self.output_fn(
                "Backup URL: https://{}:{}/operations/{}".format(
                    self.endpoint["hostname"], self.endpoint["port"], challenge["operation_id"]
                )
            )
        self.output_fn(
            "Operation {operation_id}; payload {payload_sha256}; backup {endpoint_id}; "
            "original policy {policy_id}.".format(**challenge)
        )
        self.output_fn("Enter approve " + challenge["nonce"] + " or reject")
        remaining = min(TTL_NS, deadline - self.clock()) / 1_000_000_000
        if remaining <= 0:
            return None
        result: queue.Queue[str | None] = queue.Queue(maxsize=1)

        def read() -> None:
            try:
                value = self.input_fn()
            except (EOFError, OSError):
                value = None
            except Exception:
                value = None
            result.put_nowait(value)

        threading.Thread(target=read, name="recovery-consent-input", daemon=True).start()
        try:
            return result.get(timeout=remaining)
        except queue.Empty:
            return None
