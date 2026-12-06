# Phase 3 operation evidence

`pqc_model.evidence_v3.assess(envelope)` classifies measured observations across
all TCP connections of a logical operation. It does not import predictions,
client configuration rules, or the v1 single-attempt classifier. The contract is:

```python
{
    "schema": "operation-evidence/v3",
    "operation_id": "immutable operation identity",
    "payload_sha256": "64 lowercase hex characters",
    "allowed_group_ids": [4588],  # original policy, never the fallback offer
    "server_capture": {"events": [...], "complete": True},
    "wire": {"observations": [...], "complete": True},
    "cleanup_ok": True,
    "client_invocations": [],  # optional raw diagnostic records
}
```

Server events come unchanged from `LocalTLSServer.capture_snapshot()` with
`capture_plaintext=True`: `seq`, `monotonic_ns`, `attempt_id`, `connection_id`,
`kind`, and `details`. Wire observations come unchanged from `V2Relay` and retain
its integer connection identities and ClientHello diagnostics. Server and relay
identities occupy separate namespaces. Correlation uses the actual relay
`upstream_local_port` and server `tcp_accept.details.peer_port`, never ordinal
position, client retry counters, group labels, or claimed predictions. Port reuse
or ambiguous mappings make complete operation classification inconclusive.
Collect a single uninterrupted operation capture; do not reset per connection.

`PASS` requires finalized server and relay capture, successful cleanup, a unique
mapping for every observation and accepted TCP connection, consistent event
order and plaintext totals, and complete per-connection capture. An established
connection requires an observed final ServerHello group and a full TLS 1.3
non-resumed server handshake. Failed handshakes can establish zero delivery only
with the pre-parser capture installed and a matching finalized zero-byte close.
An empty capture establishes neither PASS nor zero.

`VIOLATION` requires a correlated final selected group outside the original
policy and actual positive pre-parser plaintext on that connection following
the full handshake. A partial request, timeout, missing later close, or incomplete
different connection cannot erase that positive witness. Group offer alone,
an HRR request alone, client exit status, and body-level logs alone are insufficient.
Missing or malformed evidence otherwise yields `INCONCLUSIVE` with reasons.

The result separates safety from application outcome. `accepted_copies` counts
server acceptance events only when operation and payload hashes match a prior
body receipt and positive pre-parser capture. `duplicate_delivery` means more
than one such copy. `completion` reports `completed` for an observed matching 2xx
response, `http_error` for an observed matching error response, `accepted` when
the server accepted without a response witness, `failed` for verified zero
delivery, and `uncertain` otherwise. These are server observations, not proof
that a client received the response. A 503 can have complete payload delivery;
a known unsafe delivery can also complete. Positive delivery survives unrelated
missing evidence; operation-wide zero needs full correlated coverage.

Each connection reports its selected `group_id`, pre-parser `plaintext_bytes`
(null where unavailable), delivery classification, acceptance count, response
status, and reasons. No request body is reconstructed from hashes. Matching hashes
are producer-observed identity checks, not independent cryptographic reproduction.
This classifier is an integrity check on local fixture records, not an authenticated
forensic log verifier; it cannot prove that an arbitrary producer reported truth.

`capability_admission(envelopes, required_group_ids=(4588, 29))` is a separate
prerequisite helper. It requires PASS probe envelopes and matching accepted 2xx
requests on each required actually selected group. This does not establish TLS
implementation independence, retry behavior, or campaign results. Probe policy
must allow the probed groups. Campaign policy remains the original campaign
policy.

## Local verification

`python -m unittest pqc_model.test_evidence_v3` covers multiple connections,
duplicates, policy violations with partial and missing evidence, 503 delivery,
strict numeric metadata, port binding mutations, malformed input, admission,
and source immutability. Tests use synthetic records and do not themselves claim
a measured client retry or a deployed vulnerability. Initial test execution failed
because the new classifier did not yet exist. A further mutation exposed Python
boolean/integer equality in cumulative counts; its failing test preceded the fix.
Live campaign evidence and independent review are separate from these unit tests.
