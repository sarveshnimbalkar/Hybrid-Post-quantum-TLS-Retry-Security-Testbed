# Phase 3 implementation audit and experiment boundaries

The implementation is local. No Phase 3 code or data has been pushed. Tests use
synthetic payloads and listeners on `127.0.0.1`; no firewall, Defender, security
rule, OS trust-store or port-forward configuration was changed.

## Workflows and scope

The installed EGM Combined wrapper routed bounded implementation to EGM Lite.
Coding and checking were explicitly authorized by the user. Fresh-context
codebase-details reviewers inspected runtime/evidence, clients and campaign
protocol in separate scopes. Findings were repaired and independently reviewed.
This records observed reviews; it is not a claim that every EGM workflow, a full
formal spec-compliance workflow, or an independent TLS observer was executed.

Initial source baseline was `41c631d`. The earlier unapproved design draft was
preserved. The source files and client binaries are measured before campaigns;
exact prediction manifests must occur in local Git history before execution.

## Confirmed issues repaired

- **Client identity validation:** Go struct decoding accepted case variants of
  `operation_id`. Exact-key and duplicate checks now reject ambiguous identity
  before networking. Four regression cases failed before the repair. Java's
  Unicode escape parser also accepted non-ASCII hexadecimal digits; an offline
  regression failed before restricting escapes to ASCII hexadecimal characters.
- **Java shutdown:** a framed response was read, then the socket closed before
  peer EOF. Two late TLS alerts could cause a relay I/O error. Reading peer EOF
  within the existing deadline removed the error; the isolated earlier build
  failed the capability regression, while the repaired H/C probes passed.
- **Evidence lifecycle:** contradictory handshake-failure closure following a
  completed handshake could pass; this mutation now yields INCONCLUSIVE.
- **Capability and preregistration binding:** probe records now bind actual
  configuration, runtime, raw hashes and groups. Rows must match the exact
  registered six-case × eleven-configuration matrix. Changed files cannot reuse
  capability admission or produce a completed campaign summary.
- **Runtime provenance:** curl rows now measure the selected curl executable.
  Java pins include the complete selected JDK, not only its launcher. Windows
  curl pins also include all DLLs beside its executable. External DLL search
  paths and Linux shared-library closure remain outside that explicit coverage.
- **Cached build integrity:** verifying the downloaded archive alone did not
  validate a pre-existing extraction. Cached bytes are now compared against
  verified archive members, with unexpected files and unsafe archive paths
  rejected before executing the toolchain.
- **Scenario validity:** fault journals were retained but not an acceptance
  input. `execution_v3.py` now checks actual session ordering, fault action,
  trigger bytes, reset outcomes and capability events independently of safety.
  A safe operation under an incorrectly applied scenario is not an accepted
  experiment. The strict gate also requires exactly 66 rows and 11 configurations.

Input/mutation regressions and focused tests were run during repairs. An interim
combined run failed because the mocked server lacked a real capability-event
list; the test fixture was corrected without weakening production validation.
Initial toolchain runs using an unsuitable system Python failed hybrid tests;
those results were not treated as successful verification. The final suite uses
the recorded MSYS Python/OpenSSL toolchain.

## Experiment integrity

The first preregistration is local commit
`6d72b4f1307713be854f956bb9d687bb0a48b2c6`. Its original campaign is preserved
under [verification records](phase3-verification/README.md). The later validation
and curl pin repairs do not rewrite that historical experiment.

The replication manifest is local commit
`533049c` and binds the repaired source. All 66 prediction objects were checked
equal to the original hypotheses before the repeat. This is a repeat after
observing the original outcomes, not a second blind preregistration. No observed
result was relabelled as an advance prediction.

One original prediction was contradicted: curl `--retry` opened a second
connection after the drop produced a connection timeout (curl code 28), preserved
the hybrid group and completed. The original hypothesis predicted no retry.
The strict zero-mismatch acceptance gate must reject this campaign; preserving
an RQ4 finding is preferable to silently rewriting expectations.

## Verification and limitations

Before the progress-write repair, the regression run on 6 December 2026: **269 model tests passed
in 152.682 seconds, 22 legacy tests passed in 7.548 seconds, zero skips**.
The cached-toolchain build passed Go tests/vet and 29 Java offline assertions;
four Java CLI validation tests also passed on the resumed source.

Go race testing remains unverified because the available C compiler did not
support the required 64-bit mode. Phase 3 Linux/Docker execution, independent
observer comparison and N=30 repeated campaigns have not been established.
Only the selected, pinned Windows configurations and scenarios can support
behavior claims. Narrowing wrappers are deliberately programmed controls, not
discovered vulnerable defaults. Server-observed completion does not establish
that a client consumed the response.

This audit does not prove absence of all bugs, novelty or publication readiness.

## Resumed Windows persistence repair

The first repaired-source repeat stopped after retaining 55 result rows when
Windows denied atomic replacement of `progress.json` (WinError 5). The original
progress snapshot still showed 54 completed rows; the results file had already
retained the next row. No completed summary was produced. The partial evidence
and traceback are preserved under `phase3-verification/campaign-interrupted/`.

The Phase 3 evaluator now retries only Windows access/sharing errors 5/32,
at most five retries with short backoff, while retaining atomic replacement.
Other errors and persistent denial still raise. Tests cover transient success,
bounded persistent failure and no retry on non-Windows hosts. The focused
36-test evaluator/execution/gate run passed after this repair. The exact cause
of the original lock was not established; a concurrent reader is plausible,
not a confirmed root cause.

A final repeat is bound by local commit `2ff8c36`, with all 66 hypotheses
unchanged. The interrupted repeat also retained an inconclusive Java-narrowing
drop row: server handshake timeout, Windows socket-abort error and zero observed
plaintext. Its cause remains unestablished. It is not relabelled as PASS or
discarded merely because another run completes.

## Final observed outcome

The final source passed **270 model tests in 99.105s and 22 legacy tests in 3.566s**,
zero skips. All 66 final campaign rows executed and passed scenario validation;
56 PASS and 10 labelled narrowing-control VIOLATIONs, zero INCONCLUSIVE. The one
curl-drop prediction mismatch persisted, so strict zero-mismatch acceptance
remains rejected. All 66 verdicts were reassessed offline and 886 referenced
artifact hashes verified, with exact frozen source/runtime agreement.
See PHASE3_RESULTS.md and phase3-verification/offline-verification.json.

Engineering judgment, not certification: Engineering 7/10 (tested Windows path,
Linux integration pending); Rigor 6/10 (preregistration and mismatch reporting,
N=30 and independent observers pending); Reproducibility 6/10 (pinned local
toolchains and public evidence, host-specific prereg paths); Research value 6/10
(provisional, a measured non-seeded retry result with limited scope). Paper,
Innovation and Impact remain conditional/unrated until their later phase and
human evidence gates are completed. No claim of publication acceptance follows.
