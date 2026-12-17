# Approved-fallback working-model validation

The user chose a separate policy lane authorizing hybrid or classical key
exchange before each designated compatibility operation. Existing hybrid-only
studies and clients remain fixed. See [the technical protocol](PROTOCOL.md).

| Module | Changes / validation | Remaining limits |
| --- | --- | --- |
| Optional Java guard, 2d5166de | Original-allowlist subset check; 23 offline assertions | default/retry fixed offers only; one JSSE stack |
| Refusal monitor, 50339782 | Bounded loopback listener; four lifecycle tests | Local operator controls environment; no TLS verdict |
| Study driver, ceff4794 | Predeclared paired schedule, source/class/tag checks; eight tests | Pinned Linux ARM64 lane |
| Reporter, 519a8454 | Six tests; unknowns/deviations retained; paired bootstrap | Descriptive shared-host timing including startup |
| Smoke controls | Final ten invocations match all declared outcomes | N=1 per cell, no rate inference |
| Regression | 405 pinned tests; 18 focused tests; unchanged full golden gate | Strict mypy remains eight configured modules |
| Independent review | No blocking findings after monitor/outcome corrections | See review history for scope |

<!-- BEGIN VERIFIED RESULTS -->
Formal acquisition: **300/300 invocations**, all declared pairs retained; source/runtime unchanged.

| Condition | Baseline completed | Guarded completed | Guard refusals / observed decisions | Descriptive refusal Wilson 95% | Complete zero-connect refusals |
| --- | --- | --- | --- | --- | --- |
| hybrid-success | 30 | 30 | 0/30 | 0.00%–11.35% | 0 |
| classical-success | 30 | 30 | 0/30 | 0.00%–11.35% | 0 |
| approved-fallback | 30 | 30 | 0/30 | 0.00%–11.35% | 0 |
| same-policy-retry | 30 | 30 | 0/30 | 0.00%–11.35% | 0 |
| forbidden-proposal | 30 | Not a TLS acquisition | 30/30 | 88.65%–100.00% | 30 |

Paired guard-entrypoint minus baseline process time, including JVM startup:

| Authorized condition | Complete valid pairs | Mean difference (ms) | Bootstrap 95% interval (ms) |
| --- | --- | --- | --- |
| hybrid-success | 30 | 0.147 | [-0.419, 0.727] |
| classical-success | 30 | -0.073 | [-0.791, 0.512] |
| approved-fallback | 30 | 0.083 | [-0.810, 0.851] |
| same-policy-retry | 30 | -0.999 | [-2.778, 0.342] |

Every timing interval crosses zero. This experiment does not resolve a measurable guard-wrapper overhead or establish zero cost. Negative means do not establish speedups.
No authorized refusal was observed; per-cell uncertainty remains wide. These fixture-specific shared-host observations do not establish a production false-block rate.
<!-- END VERIFIED RESULTS -->

The initial smoke used the old TLS fixture for a refusal; its empty server
capture was incomplete. That historical smoke is retained. The final monitor
uses a separate record, and no classifier verdict is manufactured for refusal.

Vulture exit 3 retains two scoped candidates: `ConnectionTrap.port` is consumed
by runtime_v3._client_input; the unused traceback argument is the standard
context-manager callback position. No callable or callback was deleted.
Ruff/format and the configured strict mypy scope pass. New Python helpers have
Radon complexity at most 15. The old golden file is unchanged.

Run offline report generation into a fresh output directory:

```sh
python -m scripts.compatibility_report \
  --study artifacts/compatibility-2026-12-17/formal-n30 \
  --output docs/compatibility-2026-12-17/report-fresh
```

The reporter verifies manifest/results hashes against the integrity record and
retains declared denominators, unknowns, measurement issues and expectation
deviations. It does not resolve acquisition interruptions by rerunning them.
The unsigned local premeasurement tag is `compatibility-allowlist-2026-12-17`.
It binds manifest SHA256 `b60c8f74bfce52fde3117b2455aa7edc71b4dc4f3bcf9bce59b1f430f0e0eff0`.
The run used `python3 -B -m scripts.compatibility_study --run` in the optional
pinned container, with `--output /workspace/artifacts/compatibility-2026-12-17/formal-n30`
and `--tag compatibility-allowlist-2026-12-17`.
Acquisition has 4,511 public files, with 548 disposable private keys excluded;
all public Git blobs matched worktree bytes. Offline verification reproduced 270
original TLS assessments, checked 3,510 registered artifact hashes and bound the
30 listener records plus 300 invocation summaries. The initial verification
count included 60 listener files as artifact hashes; that provisional record is
retained under `verification-initial-counting` and superseded by `verification`.

Regenerate the result tables with `python docs/compatibility-2026-12-17/render_notes.py --write`;
use `--check` for byte comparison. `formal-report/summary.json`, `verification`,
`result-review.md` and `acquisition-file-hashes.json` contain the detailed checks.
Source-only Git archive verification passed: both document generators and the
complete acquisition verifier reproduced identical results with zero disposable
private-key files in the new study. See `source-only-proof.json`.
`verify_acquisition.py --study artifacts/compatibility-2026-12-17/formal-n30 --output <fresh-dir>`
reproduces assessment/hash checks without private keys or a Java installation.
Windows-specific root cause remains unresolved. Paper work,
publication, pushes and all held classifier-behavior proposals remain on hold.
