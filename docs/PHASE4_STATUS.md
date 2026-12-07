# Phase 4: independent observations and rigor

Phase 4 implementation and the full tagged repeat campaign completed locally;
external comparisons, compatibility-cost and platform gates remain open. Source and Markdown reports are published separately from the local raw evidence
and preregistration tags.
All live fixtures bind only loopback, use synthetic data and disposable CAs.
There are no firewall, packet-driver, OS trust-store or persistent power-plan changes.

## Implemented components

- [capture_v4.py](../pqc_model/capture_v4.py): bounded, connection-local TLS byte
  streams received by the relay, including bytes later withheld by a fault.
- [observer_v4.py](../pqc_model/observer_v4.py): Scapy 2.6.1 decoding, independent
  of project TLS parsers. Unknown/incomplete parsing never means policy PASS.
- [compare_v4.py](../pqc_model/compare_v4.py): independently written linked and
  unlinked finite baselines plus controlled field ablations. Comparisons use the
  project operation assessor as a reference, not asserted independent ground truth.
- [statistics_v4.py](../pqc_model/statistics_v4.py): actual denominators, Wilson
  intervals, joint-outcome variability and explicit empty samples.
- [mutation_v4.py](../pqc_model/mutation_v4.py): real source mutants in isolated
  temporary copies; invalid mutants and timeouts are not counted as kills.
- [repeat_v4.py](../pqc_model/repeat_v4.py): annotated-tag preregistration, frozen
  source/client/server/dependency hashes, durable per-task recording, exclusive
  driver lock, evidence-checked resume and cancellation of queued work.
- [fixture_pin_v4.py](../pqc_model/fixture_pin_v4.py): records the actual Python
  SSL/socket runtime and selected certificate generator, with bounded Windows DLL
  coverage. This is not loaded-library attestation or complete OS provenance.
- [awake_v4.py](../pqc_model/awake_v4.py): requests Windows automatic idle-sleep
  prevention only during the driver. Display and lock settings are unchanged;
  manual suspend remains possible and the request clears on exit.
- [prior_art_v4.py](../pqc_model/prior_art_v4.py): runs a reviewed, hash-bound
  original passive parser offline on derived per-connection pcap envelopes.

## Evidence so far

The seven-row feasibility pilot compared identical relay TLS streams, including
a genuine HRR. This was not the N=30 campaign. The external parser processed ten
pilot connections with schema-valid output. Its packet headers, packetization and
timestamps were synthetic; no original packet timing or peer-delivery claim follows.
Read [observer](PHASE4_OBSERVER.md), [rigor](PHASE4_RIGOR.md) and
[prior-art](PHASE4_PRIOR_ART.md) scope records.

Three selected code mutants were killed; this is not a comprehensive mutation
score. An initial invalid mutant is retained separately. Fresh reviewers found
and repairs addressed orphan events, duplicate parser identity reuse, completed
execution loss on parsing failure, insufficient resume binding, and queued work
continuing after cancellation. Reports describe only their inspected scopes.

The first tagged one-pass driver check attempted 66 rows while the laptop was
later confirmed to have slept/suspended. It retained one certificate-generator
timeout and multiple inconclusive Java connections. Its negative remaining
process timeout and large timing gaps are preserved, not treated as controlled
latency data. No claim is made that suspend explains every socket error.

## Full repeat campaign

The declared full population is six selected Phase 3 cases × eleven pinned
configurations × thirty repeats = 1,980 attempted executions. Concurrency is
frozen, and failures remain attempts rather than being rerun until successful.
Incomplete attempts remain explicit unknowns on resume. Wilson intervals are
descriptive and do not establish independent trials on one shared laptop.

The full campaign completed on 2026-12-06: all 1,980 attempts have recorded
verdicts, with zero execution/postprocessing errors, 11 invalid scenarios and
169 model-mismatch rows. Reference safety is 1,579 PASS, 281 VIOLATION and
120 INCONCLUSIVE. See [actual results](PHASE4_RESULTS.md) and
[recorded causes and unknowns](PHASE4_DIAGNOSTICS.md). Pilot results and the
suspended one-pass diagnostic remain separate from N=30. Prior observations
are declared in the hypotheses; the repeat is not a blind preregistration.
H3 retains the original strong linkage claim and is allowed to be false: some
unlinked cases are already decidable. Field ablations measure these finite
baselines' behavior, not universal necessity of every field.

## Open limitations and human gates

The [subsequent code audit](PHASE4_BUG_AUDIT.md) repaired cookie-only HRR
observation and malformed-input handling. Original acquisition records and the
preregistration tag remain unchanged; the current repaired tree has different
source hashes.

- The IEEE verifier/full text remains unavailable; no comparison is fabricated.
- Running the accessible passive parser on transformed input is not reproduction
  of its paper's live experiments or an exhaustive novelty/overlap review.
- Approved compatibility fallback false-block counts are unmeasured by the
  strict-hybrid matrix; the field is null, not a fabricated zero.
- Windows native data does not certify Linux/container Phase 4 execution. The
  Dockerfile prepares the hash-pinned offline Scapy dependency; its new image
  has not been verified here.
- Classifier field-ablation outcomes are not proof of a globally minimal evidence
  specification. Shared capture, OS timing and configuration selection limit claims.
- Seeded narrowing wrappers remain positive controls, not discovered vulnerabilities.
