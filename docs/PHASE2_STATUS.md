# Phase 2: local implementation and verification

Phase 2 is implemented. The release audit found and repaired two further issues;
read the [release audit](PHASE2_RELEASE_AUDIT.md) before the historical results
below. Publication was explicitly authorized on 3 December 2026, conditional on
the release checks. The pinned Docker/CI acceptance is a separate check; native
results alone do not establish container acceptance.

## What changed

- Genuine HTTP 503 responses are a post-handshake control. The guarded arm stops
  after positive plaintext receipt. A separately labelled reference arm retries
  after 503 and demonstrates duplicate delivery.
- Server hybrid capability can turn off or on after N accepted TCP connections.
  An HRR exchange stays within one connection.
- Legitimate HelloRetryRequest group switching has ordered-offer controls and
  captured ClientHello shares. Strict policy still blocks classical offers;
  compatible policy permits its declared groups.
- Reset/drop events retain deterministic wire triggers. Partial plaintext receipt
  remains evidence even if parsing or the eventual response fails.
- The v2 generator, pure model, runtime, assessor and evaluator are separate
  modules. See the [model and module guide](model/README_V2.md).

Safety PASS means the observed group-policy check passed. It does not mean HTTP
success, at-most-once delivery or general TLS security. Seeded violations are
positive controls, not discovered deployed vulnerabilities.

## Final release checks on 3 December 2026

After the two release-audit repairs, Windows and Kali each passed **207 model
tests + 22 legacy tests**, zero skips. Each nine-row live smoke passed with
zero execution failures, model mismatches or inconclusive rows. The initial
Kali certificate-generation timeout and successful rerun are both retained in
the [release audit](PHASE2_RELEASE_AUDIT.md). The source fingerprint covers the
same 72 files on both operating systems.

## Historical verification recorded on 2 December 2026

| Check | Windows | Kali |
| --- | --- | --- |
| Model suite | 205 passed, zero skips | 205 passed, zero skips |
| Legacy suite | 22 passed, zero skips | 22 passed, zero skips |
| Live v2 smoke | 9 rows, 8 unique cases | 9 rows, 8 unique cases |
| Execution failures / model mismatches / inconclusive rows | 0 / 0 / 0 | 0 / 0 / 0 |

Each smoke has eight PASS rows and one expected seeded VIOLATION. One reference
row demonstrates two accepted copies after HTTP 503. The Windows and Kali verdict
tables agree. These use the same curl/OpenSSL stack family on two operating
systems, not independent TLS implementations.

Records: [Windows tests](phase2-verification/windows-tests.log),
[Windows legacy tests](phase2-verification/windows-legacy.log),
[Kali tests](phase2-verification/pqc-phase2-tests-complete.log),
[Kali smoke command](phase2-verification/pqc-phase2-demo-complete.log),
[Windows summary](phase2-verification/windows-summary.json),
[Kali summary](phase2-verification/linux-summary.json), and
[cross-platform comparison](phase2-verification/cross-platform.json).
The [source fingerprint](phase2-verification/source-sha256.json) covers 72 source,
configuration and fixture files; the staged Kali source matched those bytes.
Full smoke evidence remains in the ignored local artifacts directories.

Intermediate failures are retained: an initial Windows report-directory rename
failed for an unestablished reason; an intermediate handler change broke a test
double lacking a response-status field. The compatibility fallback was repaired,
and the final full suites above passed. See the retained
[rename failure](phase2-verification/windows-initial-rename-error.log) and
[handler failure](phase2-verification/windows-handler-compatibility-error.log).

## Declared model bounds

Counts below are totals through the indicated depth, before and after pruning.
V1 uses one profile and six tokens; v2 uses eight tokens and six capability/offer
profile combinations, with capability threshold N=1. The populations differ.

| Version | Bound | Raw | Kept | Pruned |
| --- | --- | --- | --- | --- |
| v1 | 1 | 6 | 6 | 0 |
| v1 | 2 | 42 | 30 | 12 |
| v1 | 3 | 258 | 126 | 132 |
| v2 | 1 | 48 | 48 | 0 |
| v2 | 2 | 432 | 344 | 88 |
| v2 | 3 | 3504 | 2168 | 1336 |

The frozen v2 cases and expected digest cover 2,168 cases and 17,344 pure model
predictions across two policies and four arms. Tests recompute their digests.
This is bounded enumeration of the declared model, not exhaustive verification
of TLS. The full population was not executed live. V1 frozen fixtures are unchanged.

## Run locally

With a compatible native Python/OpenSSL/curl toolchain:

```sh
make RUNNER=native test
make RUNNER=native demo-v2
```

Or run the evaluator and its summary gate directly, using a fresh output path:

```sh
python -B -m pqc_model.evaluate_v2 --smoke --bound 2 --output artifacts/my-phase2-smoke
python -B scripts/check_suite.py --campaign artifacts/my-phase2-smoke/summary.json
```

On Windows select the verified MSYS Python and place the matching OpenSSL-backed
curl on PATH. The recorded run used `C:/msys64/mingw64/bin/python.exe`.
The evaluator requires explicit `--smoke` or `--all`; the latter can execute a
large campaign and has not been run for this phase. `make demo-v2` prepares the
Docker route, which still requires verification with the pinned image.

## Review and remaining limits

Read the [design review](PHASE2_DESIGN_REVIEW.md),
[runtime review](PHASE2_RUNTIME_REVIEW.md),
[evidence coverage](PHASE2_EVIDENCE_COVERAGE.md),
[HRR feasibility record](PHASE2_HRR_FEASIBILITY.md), and
[final review](PHASE2_FINAL_REVIEW.md).
Reviews and tests provide bounded evidence, not a guarantee of no remaining bugs.

The v2 assessor shares v1 witness helpers; independent observer comparison was
not performed. Summaries explicitly record `not_performed_v2` rather than an
invented zero-disagreement result. Phase 3/4 independent implementations,
larger repeated campaigns and paper acceptance gates remain future work.
This is a local synthetic loopback research fixture, not a public deployment.
