# Phase 3 verification records

The original 66-row campaign is preserved under `campaign-original/`. It was
run against preregistration commit `6d72b4f1307713be854f956bb9d687bb0a48b2c6`,
before the subsequent scenario-validation and curl-DLL provenance repairs.
Its summary records zero execution exceptions, zero inconclusive safety
verdicts, and one model mismatch. It is historical evidence, not certification
of the later source. Disposable private keys were excluded from this copy.

The narrowing wrappers are labelled positive controls. Their violations do
not establish a deployed library vulnerability. All other configurations
were safe under these selected cases, versions and constraints. Server-observed
completion is reported separately from client acknowledgement.

The curl `--retry` / drop mismatch is retained: the raw log reports curl error
28 (connection timeout) and the process opens a second connection, preserving
the hybrid group and completing the request. The prior hypothesis predicted
one failed connection. No expected labels were rewritten after observation.

The first repaired-source repeat stopped on a Windows progress-file replacement
error, retaining 55 results (one inconclusive) under `campaign-interrupted/`.
The final repeat completed under `campaign-final/`, bound by commit `2ff8c36`.
All hypotheses remained unchanged. Read [results](../PHASE3_RESULTS.md).

Final suite: 270 model and 22 legacy tests passed with zero skips. Final campaign:
66 rows, zero execution/scenario failures, zero inconclusive, one prediction
mismatch. `strict-gate.log` records the expected rejected result.
`offline-verification.json` records 66 reassessments and 886 verified artifact
hashes. Raw H/C admission evidence is in `capabilities-final/`.

Public samples omit private test keys. Manifest paths retain their original
local host bindings; copying a sample is not a portable runnable preregistration.
No remote pushes or firewall/security-rule changes were made.
