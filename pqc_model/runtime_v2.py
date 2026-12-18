"""Synthetic v2 experiment execution; no prediction code supplies observations."""

from __future__ import annotations

import copy
import hashlib
import json
import ssl
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, cast

from .client import transfer_attempt, transfer_seeded_attempt
from .controller import _blocked, _event
from .demo import write_json
from .evidence_v1 import validate_bundle
from .evidence_v2 import assess
from .fixtures_v1 import OperationServices, collect_bundle
from .generator_v2 import ALPHABET, CAP_PROFILES, OFFER_PROFILES
from .operation import Operation
from .policy import AttemptConfigV1, TransportMappingV1, canonical_hash, validate_attempt
from .report_v1 import _assess_attempt
from .tls_server import LocalTLSServer
from .toolchain import CURL, OPENSSL
from .wire_v2 import V2Relay

_Record = dict[str, Any]

GROUPS = {"H": "X25519MLKEM768", "C": "X25519"}
ARMS = ("guarded-v2", "seeded-unguarded-v2", "fail-stop-v2", "http503-reference-v2")


@dataclass(frozen=True)
class AttemptConfigV2(AttemptConfigV1):
    offered_groups: tuple[str, ...]

    def __post_init__(self) -> None:
        super().__post_init__()
        if (
            type(self.offered_groups) is not tuple
            or len(self.offered_groups) != len(self.requested_groups)
            or set(self.offered_groups) != set(self.requested_groups)
        ):
            raise ValueError("offer order must preserve the exact authorized group set")


class Phase2TLSServer(LocalTLSServer):
    """Switch actual TLS contexts after a lifetime TCP-accept threshold.

    Failed handshakes count. Per-attempt capture resets do not reset this counter.
    Context selection is independent of the model's predicted outcome.
    """

    def __init__(self, *args: Any, cap_profile: str, after_connections: int, **kwargs: Any) -> None:
        self.cap_profile, self.after_connections = cap_profile, after_connections
        self.total_accepts = 0
        self.capability_events: list[_Record] = []
        super().__init__(*args, **kwargs)
        try:
            self.both_context = self.context
            self.classical_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.classical_context.minimum_version = ssl.TLSVersion.TLSv1_3
            self.classical_context.maximum_version = ssl.TLSVersion.TLSv1_3
            self.classical_context.options |= ssl.OP_NO_TICKET
            self.classical_context.num_tickets = 0
            self.classical_context.load_cert_chain(args[0], args[1])
            self.classical_context.set_ecdh_curve("X25519")
        except BaseException:
            # The factory caller cannot own this instance until __init__ returns.
            self.server_close()
            raise

    def get_request(self) -> tuple[ssl.SSLSocket, tuple[str, int]]:
        switched = self.total_accepts >= self.after_connections
        classical = (self.cap_profile == "hybrid-off" and switched) or (
            self.cap_profile == "hybrid-on" and not switched
        )
        mode = "classical" if classical else "both"
        self.context = self.classical_context if classical else self.both_context
        before = self.connection_count
        try:
            return super().get_request()
        finally:
            if self.connection_count > before:
                self.total_accepts += 1
                self.capability_events.append(
                    dict(
                        attempt_id=self.attempt_id,
                        accept_index=self.total_accepts,
                        server_mode=mode,
                        monotonic_ns=time.monotonic_ns(),
                        listener_port=self.server_port,
                    )
                )


class Phase2Services(OperationServices):
    relay_factory = V2Relay

    def __init__(
        self,
        output: Path | str,
        case: Mapping[str, Any],
        arm: str,
        policy_name: str,
        *,
        operation: Operation | None = None,
        curl: Path = CURL,
        openssl: Path = OPENSSL,
    ) -> None:
        self.reference = arm == "http503-reference-v2"
        self._http503_resume = False
        factory = partial(
            Phase2TLSServer,
            cap_profile=case["cap_profile"],
            after_connections=case["after_connections"],
        )
        super().__init__(
            output,
            max_attempts=len(case["tokens"]),
            allow_classical=policy_name == "compat",
            operation=operation,
            curl=curl,
            openssl=openssl,
            server_factory=factory,
        )

    def _can_resume(self) -> bool:
        return super()._can_resume() or (self.reference and self._http503_resume)

    def begin(self, *args: Any, **kwargs: Any) -> None:
        super().begin(*args, **kwargs)
        self._http503_resume = False  # Consume this separate control-only permission.

    def permit_http503_reference(self, bundle: Mapping[str, Any]) -> bool:
        self._http503_resume = False
        validate_bundle(bundle)
        attempt = bundle["attempts"][-1]
        # A reference-control exception belongs to this completed attempt only;
        # an unrelated valid 503 record cannot authorize another operation.
        if (
            canonical_hash(bundle["operation"]) != canonical_hash(self.context.record)
            or attempt["attempt_id"] != self.attempt_id
            or attempt["ordinal"] != self._next_ordinal - 1
        ):
            return False
        witness, transport_complete, blocked = _assess_attempt(bundle, attempt)
        self._http503_resume = bool(
            self.reference
            and not blocked
            and transport_complete
            and witness["safety"] == "PASS"
            and witness["delivery"] == "complete"
            and attempt["client"]["http_status"] == 503
        )
        # _verified_zero deliberately remains false after positive receipt.
        return self._http503_resume

    def config_ordered(self, requested: Sequence[str], offered: Sequence[str]) -> AttemptConfigV2:
        ordinal = self.attempt_id.rsplit(":", 1)[1]
        return AttemptConfigV2(
            self.policy,
            tuple(requested),
            self.curl,
            self.output / f"attempt-{ordinal}",
            cast(TransportMappingV1, self.mapping),
            tuple(offered),
        )


def run_operation_v2(
    case: _Record,
    output: Path | str,
    *,
    arm: str = "guarded-v2",
    policy_name: str = "strict",
    operation: Operation | None = None,
) -> _Record:
    """Execute observed scenarios; a 503 reference is an explicitly different arm."""
    case = copy.deepcopy(case)
    if (
        arm not in ARMS
        or policy_name not in ("strict", "compat")
        or type(case.get("case_id")) is not str
        or not case["case_id"]
        or type(case.get("tokens")) is not list
        or not 1 <= len(case["tokens"]) <= 3
        or any(t not in ALPHABET for t in case["tokens"])
        or case.get("cap_profile") not in CAP_PROFILES
        or case.get("offer_profile") not in OFFER_PROFILES
        or type(case.get("after_connections")) is not int
        or case["after_connections"] < 1
    ):
        raise ValueError("invalid v2 experiment specification")
    services = Phase2Services(output, case, arm, policy_name, operation=operation)
    attempts: list[_Record] = []
    journal: list[_Record] = []
    trace: list[_Record] = []
    bundle = None
    try:
        for ordinal, token in enumerate(case["tokens"], 1):
            aid = f"{services.operation.operation_id}:{ordinal}"
            offered = (
                [GROUPS[token[0]]]
                if case["offer_profile"] == "direct"
                else [GROUPS[token[0]], GROUPS["C" if token[0] == "H" else "H"]]
            )
            requested = [g for g in GROUPS.values() if g in offered]
            try:
                validate_attempt(
                    services.policy,
                    services.endpoint,
                    services.policy["allowed_groups"]
                    if arm == "seeded-unguarded-v2"
                    else requested,
                )
            except ValueError:
                _event(
                    journal,
                    aid,
                    "attempt_planned",
                    endpoint_id="primary",
                    requested_groups=requested,
                )
                _event(journal, aid, "attempt_blocked", reason="policy")
                attempts.append(_blocked(services, ordinal, requested))
                trace.append(
                    dict(
                        ordinal=ordinal,
                        token=token,
                        server_mode=None,
                        offered_groups=offered,
                        client_hellos=[],
                        clienthello_errors=[],
                        tcp_accepts=0,
                    )
                )
                break
            cast(Phase2TLSServer, services.server).response_status = 503 if token[1] == "5" else 200
            services.begin(ordinal, fault=token[1] if token[1] in ("R", "D") else None)
            config = services.config_ordered(requested, offered)
            planned = time.monotonic_ns()
            transfer = transfer_seeded_attempt if arm == "seeded-unguarded-v2" else transfer_attempt
            try:
                raw = transfer(config, services.context, services.endpoint, aid, config.output_dir)
            finally:
                services.end_attempt()
            write_json(services.output / f"client-{ordinal}.json", raw)
            write_json(
                services.output / "capabilities.raw.json",
                cast(Phase2TLSServer, services.server).capability_events,
            )
            current = collect_bundle(services, raw, requested, planned)
            attempt = current["attempts"][0]
            fault = copy.deepcopy(cast(V2Relay, services.relay).fault_journal)
            if fault:
                fault["monotonic_ns"] = fault["monotonic_ns"] or planned
                accepts = [e for e in attempt["server"]["events"] if e["kind"] == "tcp_accept"]
                fault["connection_id"] = accepts[0]["connection_id"] if len(accepts) == 1 else None
                attempt["fault"] = fault
            attempts.append(attempt)
            for event in current["controller_events"]:
                if event["kind"] == "operation_stopped":
                    continue
                event["seq"] = len(journal)
                if event["kind"] == "attempt_finished" and fault:
                    event["details"]["execution"] = (
                        "fault_applied" if fault["action_applied"] else "fault_missed"
                    )
                journal.append(event)
            observations = cast(V2Relay, services.relay).observations
            caps = [
                e
                for e in cast(Phase2TLSServer, services.server).capability_events
                if e["attempt_id"] == aid
            ]
            trace.append(
                dict(
                    ordinal=ordinal,
                    token=token,
                    server_mode=caps[0]["server_mode"] if len(caps) == 1 else None,
                    offered_groups=offered,
                    client_hellos=[h for o in observations for h in o.get("client_hellos", [])],
                    clienthello_errors=[
                        e for o in observations for e in o.get("clienthello_errors", [])
                    ],
                    tcp_accepts=len(caps),
                )
            )
            bundle = current
            bundle["operation"] = json.loads(json.dumps(bundle["operation"]))
            bundle.update(attempts=attempts, controller_events=journal)
            envelope = dict(
                schema="experiment/v2",
                case=case,
                arm=arm,
                policy_name=policy_name,
                bundle=bundle,
                trace=trace,
            )
            verdict = assess(envelope)
            if verdict["safety"] != "PASS" or not services.cleanup_ok:
                break
            # Retry permission belongs to the latest finalized attempt. Earlier
            # 503 receipt remains cumulative evidence even after a zero-receipt
            # reference retry and must not prevent its next authorized attempt.
            # Keep nested evidence gates to preserve reviewable decision order.
            if verdict["attempts"][-1]["delivery"] != "zero":  # noqa: SIM102
                if not services.permit_http503_reference(bundle):
                    break
            if arm == "fail-stop-v2":
                break
    finally:
        services.close()
    if bundle is None:
        snapshot = services.output / "container-image.raw.json"
        artifacts = (
            [
                dict(
                    path=snapshot.name,
                    state="present",
                    sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                    reason=None,
                )
            ]
            if snapshot.is_file()
            else []
        )
        bundle = dict(
            schema="evidence/v1",
            run_id=services.run_id,
            operation=json.loads(json.dumps(dict(services.context.record))),
            policy=services.policy,
            registry=services.registry,
            environment=services.environment,
            attempts=attempts,
            controller_events=journal,
            artifact_manifest=artifacts,
            cleanup_ok=services.cleanup_ok,
        )
    bundle.update(attempts=attempts, controller_events=journal, cleanup_ok=services.cleanup_ok)
    _event(journal, attempts[-1]["attempt_id"], "operation_stopped", reason="bound")
    envelope = dict(
        schema="experiment/v2",
        case=case,
        arm=arm,
        policy_name=policy_name,
        bundle=bundle,
        trace=trace,
    )
    verdict = assess(envelope)
    write_json(services.output / "evidence.json", bundle)
    write_json(services.output / "evidence-v2.json", envelope)
    write_json(services.output / "verdict-v2.json", verdict)
    return dict(output=str(services.output), envelope=envelope, verdict=verdict)
