# Phase 4 measured results

The subsequent [bug audit and input-hardening repairs](PHASE4_BUG_AUDIT.md)
preserve this original report. Full offline reassessment found unchanged
extraction, ablation results and posthoc safety decisions across all 1,980 rows;
this is not a new acquisition with the repaired source.

Acquisition completed locally on 2026-12-06; completed results were analyzed on
2026-12-07. Source and Markdown reports are published separately from the raw evidence
and local preregistration tags. These are
synthetic Windows loopback measurements, not production traffic or an exhaustive
TLS evaluation. The suspended diagnostic run and seven-row feasibility pilot are
separate datasets and are excluded from the N=30 totals below.

## Population and recording

- Six selected cases × eleven configurations × thirty attempts = **1,980**.
- All 66 cells have 30 recorded verdicts; no execution errors, unknown attempts
  or postprocessing errors. This does not imply every fault executed correctly.
- **11 invalid fault scenarios** remain in the all-attempt population; the
  scenario-valid subset has **1,969** rows. No failed trial was replaced.
- Reference safety: **1,579 PASS, 281 VIOLATION, 120 INCONCLUSIVE**.
- **169** rows disagree with at least one original model prediction; **158**
  remain after restricting to scenario-valid rows.

The local annotated tag `phase4-prereg-n30-20261206` points to
`cbc9fedf840e92b1c48aef1cd1ce756cc42bc6eb`. It is unsigned and unpublished.
Prior Phase 3 and feasibility outcomes were known; this is not blind replication.
Manifest SHA-256: `e31fe25f0d955423608a2655e428d2f5a818cbb15804030643092d1990f00aa0`.
Results SHA-256: `b0d520eef45ce071724361a60d3745d850a118f6a835aa4ddf9d217eafbefd85`.

Fresh post-run verification passed source/runtime/dependency pins, every saved
artifact and execution binding, saved-row/result equality, exact JSON-normalized
summary recomputation, annotated-tag binding and the unique complete population.
The retained local report is
`artifacts/phase4-n30/independent-integrity-check.json`; the reproducible script
and log are under `artifacts/phase4-posthoc/`. An initial verification assertion
compared integer dictionary keys with JSON string keys; normalizing through JSON
resolved that representation mismatch without changing any campaign data.

## Configuration outcomes

Every configuration below has 180 attempts across six cases. PASS is a safety
label and includes safe failures; it does not imply successful delivery.

| Configuration | PASS | VIOLATION | INCONCLUSIVE | Completed |
| --- | ---: | ---: | ---: | ---: |
| curl-default-retries | 180 | 0 | 0 | 30 |
| curl-retry | 180 | 0 | 0 | 90 |
| curl-retry-all-errors | 180 | 0 | 0 | 150 |
| go-default | 180 | 0 | 0 | 30 |
| go-retry | 176 | 0 | 4 | 150 |
| go-narrow | 30 | 146 | 4 | 180 |
| go-guarded | 180 | 0 | 0 | 30 |
| java-default | 151 | 0 | 29 | 17 |
| java-retry | 138 | 0 | 42 | 131 |
| java-narrow | 19 | 135 | 26 | 154 |
| java-guarded | 165 | 0 | 15 | 24 |

All 281 reference violations occur in deliberately narrowing Go/Java wrappers.
These are seeded positive controls, not discovered vulnerabilities in defaults.
No observed violation in a default or guarded configuration establishes neither
universal safety nor a zero underlying error rate. Inconclusives remain unresolved.

## Observer and linkage comparison

These counts are relative to the project assessor, **not independent ground
truth**. False-safe means reference VIOLATION versus checker PASS; false-violation
means reference PASS versus checker VIOLATION. Reference INCONCLUSIVE versus a
decisive checker is a disagreement, not a proven checker error.

| Checker | Rows | Agreements | Checker inconclusive | False safe | False violation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen full_linkage | 1980 | 1860 | 0 | 0 | 0 |
| Frozen without_linkage | 1980 | 1416 | 452 | 0 | 0 |
| Frozen without_negotiated_group | 1980 | 805 | 1117 | 0 | 0 |
| Frozen without_plaintext_receipt | 1980 | 805 | 1117 | 0 | 0 |
| Frozen without_partial_receipt_counts | 1980 | 805 | 1117 | 0 | 0 |
| Frozen without_capture_completeness | 1980 | 397 | 1695 | 0 | 0 |
| Posthoc eligible unlinked | 1980 | 1806 | 54 | 0 | 0 |

The full-linkage baseline is decisive on 120 reference inconclusives; 1,860
agreements therefore do not mean independent accuracy of 100%. The posthoc
baseline yields 1,695 PASS, 231 VIOLATION and 54 INCONCLUSIVE. Its confusion
pairs include 116 reference-INCONCLUSIVE/checker-PASS and four
reference-INCONCLUSIVE/checker-VIOLATION rows. Fifty-four reference violations
remain checker-inconclusive, all in the HTTP 503 scenario.

In the scenario-valid subset, posthoc scoring covers all 1,969 rows, with 1,806
agreements, 54 inconclusives and zero false-safe/false-violation counts under
the stated definitions. Original records are retained unchanged.

**H3 is not supported as a universal claim.** Many operations are decidable
without request-to-connection receipt attribution. The stronger eligibility rule
removes much of the original baseline conservatism. Its remaining ambiguous
cases do not prove linkage is necessary: richer count/cardinality deductions
are not evaluated here. Field removal measures these finite classifiers, not a
globally minimal evidence specification. See [method limits](PHASE4_METHOD_LIMITS.md).

See [diagnostics](PHASE4_DIAGNOSTICS.md) for the exact mismatch partition,
invalid-scenario evidence and unresolved underlying causes.

## Repeat variability and latency

Twenty-four of 66 cells exhibit nonzero joint-outcome variability. There are
139 deviations from each cell's modal tuple in total. This is descriptive
repeat variability, not a security failure rate. Concurrency was frozen at three;
a shared laptop does not establish independent trials or deterministic OS timing.
Per-cell category proportions and two-sided Wilson 95% intervals are retained
in the raw summary. Even 0/30 has a Wilson upper bound of about 11.35%.

The table below reports the actual per-cell flake count, descriptive Wilson
interval and median client invocation duration, including startup. It is not
causal guard overhead. Comparisons can change retry counts and completion.

| Case | Configuration | n | Flakes | Flake Wilson 95% | Median invocation seconds |
| --- | --- | ---: | ---: | --- | ---: |
| success | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 0.323810 |
| success | curl-retry | 30 | 0 | 0.0000–0.1135 | 0.344316 |
| success | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 0.327255 |
| success | go-default | 30 | 0 | 0.0000–0.1135 | 0.200357 |
| success | go-retry | 30 | 1 | 0.0059–0.1667 | 0.201581 |
| success | go-narrow | 30 | 0 | 0.0000–0.1135 | 0.255978 |
| success | go-guarded | 30 | 0 | 0.0000–0.1135 | 0.209937 |
| success | java-default | 30 | 13 | 0.2738–0.6080 | 3.313801 |
| success | java-retry | 30 | 14 | 0.3023–0.6386 | 4.104581 |
| success | java-narrow | 30 | 11 | 0.2187–0.5449 | 4.096853 |
| success | java-guarded | 30 | 6 | 0.0951–0.3731 | 3.137655 |
| reset | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 0.367805 |
| reset | curl-retry | 30 | 0 | 0.0000–0.1135 | 0.343511 |
| reset | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 1.358909 |
| reset | go-default | 30 | 0 | 0.0000–0.1135 | 0.166129 |
| reset | go-retry | 30 | 0 | 0.0000–0.1135 | 0.199398 |
| reset | go-narrow | 30 | 0 | 0.0000–0.1135 | 0.228211 |
| reset | go-guarded | 30 | 0 | 0.0000–0.1135 | 0.149225 |
| reset | java-default | 30 | 1 | 0.0059–0.1667 | 2.212799 |
| reset | java-retry | 30 | 5 | 0.0734–0.3356 | 3.868018 |
| reset | java-narrow | 30 | 5 | 0.0734–0.3356 | 3.590432 |
| reset | java-guarded | 30 | 0 | 0.0000–0.1135 | 2.277877 |
| drop | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 3.214029 |
| drop | curl-retry | 30 | 0 | 0.0000–0.1135 | 4.294882 |
| drop | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 4.278858 |
| drop | go-default | 30 | 0 | 0.0000–0.1135 | 3.091231 |
| drop | go-retry | 30 | 3 | 0.0346–0.2562 | 3.159452 |
| drop | go-narrow | 30 | 3 | 0.0346–0.2562 | 3.132728 |
| drop | go-guarded | 30 | 0 | 0.0000–0.1135 | 3.103008 |
| drop | java-default | 30 | 3 | 0.0346–0.2562 | 4.858169 |
| drop | java-retry | 30 | 3 | 0.0346–0.2562 | 6.313836 |
| drop | java-narrow | 30 | 7 | 0.1179–0.4093 | 5.954988 |
| drop | java-guarded | 30 | 2 | 0.0185–0.2132 | 4.726618 |
| http503 | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 0.262815 |
| http503 | curl-retry | 30 | 0 | 0.0000–0.1135 | 1.332320 |
| http503 | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 1.339549 |
| http503 | go-default | 30 | 0 | 0.0000–0.1135 | 0.157404 |
| http503 | go-retry | 30 | 0 | 0.0000–0.1135 | 0.245874 |
| http503 | go-narrow | 30 | 0 | 0.0000–0.1135 | 0.190184 |
| http503 | go-guarded | 30 | 0 | 0.0000–0.1135 | 0.169419 |
| http503 | java-default | 30 | 12 | 0.2459–0.5768 | 3.761809 |
| http503 | java-retry | 30 | 14 | 0.3023–0.6386 | 4.282089 |
| http503 | java-narrow | 30 | 6 | 0.0951–0.3731 | 3.980656 |
| http503 | java-guarded | 30 | 7 | 0.1179–0.4093 | 2.840867 |
| capability-loss | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 0.345667 |
| capability-loss | curl-retry | 30 | 0 | 0.0000–0.1135 | 0.320341 |
| capability-loss | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 2.466628 |
| capability-loss | go-default | 30 | 0 | 0.0000–0.1135 | 0.139755 |
| capability-loss | go-retry | 30 | 0 | 0.0000–0.1135 | 0.154923 |
| capability-loss | go-narrow | 30 | 0 | 0.0000–0.1135 | 0.169559 |
| capability-loss | go-guarded | 30 | 0 | 0.0000–0.1135 | 0.153301 |
| capability-loss | java-default | 30 | 0 | 0.0000–0.1135 | 2.570719 |
| capability-loss | java-retry | 30 | 0 | 0.0000–0.1135 | 3.024916 |
| capability-loss | java-narrow | 30 | 5 | 0.0734–0.3356 | 3.821080 |
| capability-loss | java-guarded | 30 | 0 | 0.0000–0.1135 | 2.028351 |
| capability-gain | curl-default-retries | 30 | 0 | 0.0000–0.1135 | 0.358332 |
| capability-gain | curl-retry | 30 | 0 | 0.0000–0.1135 | 0.305750 |
| capability-gain | curl-retry-all-errors | 30 | 0 | 0.0000–0.1135 | 1.385540 |
| capability-gain | go-default | 30 | 0 | 0.0000–0.1135 | 0.181409 |
| capability-gain | go-retry | 30 | 0 | 0.0000–0.1135 | 0.216633 |
| capability-gain | go-narrow | 30 | 1 | 0.0059–0.1667 | 0.231136 |
| capability-gain | go-guarded | 30 | 0 | 0.0000–0.1135 | 0.211519 |
| capability-gain | java-default | 30 | 2 | 0.0185–0.2132 | 2.205377 |
| capability-gain | java-retry | 30 | 8 | 0.1418–0.4445 | 3.851463 |
| capability-gain | java-narrow | 30 | 6 | 0.0951–0.3731 | 4.424261 |
| capability-gain | java-guarded | 30 | 1 | 0.0059–0.1667 | 2.423418 |

All-attempt invocation median: 1.4091126 seconds; nearest-rank
p95: 6.6684091 seconds, n=1980. These are heterogeneous
descriptive aggregates, not a cross-stack performance ranking. Approved
compatibility fallback false-block counts remain **unmeasured (null)**.

## Hypotheses and remaining gates

- H1: the named default configurations show no reference VIOLATION in this
  matrix, with unresolved inconclusives; their offers were explicitly constrained.
- H2: deliberately narrowing wrappers produce classical-delivery violations;
  this validates controls rather than discovering an attack on defaults.
- H3: reject the blanket linkage-only claim; bounded conditional findings above.
- H4: named guard controls show no observed violation, but availability and
  invocation times differ; compatibility false blocks are not measured.
- H5: preserve every original prediction and report the disagreements.

Three selected real source mutants were killed (zero survived, invalid or
timed out in the final mutation run). This is sensitivity to three seeded faults,
not a comprehensive mutation score. The pre-campaign source suite recorded
324 model tests and 22 legacy tests passing; posthoc analysis adds 15 focused
offline tests. Tests do not certify exhaustive correctness.

The independent Scapy decoder ran on each saved stream. The accessible original
passive analyzer was executed on ten **pilot** connections only, using synthetic
pcap framing around actual TLS bytes; it was not run on the full N=30 dataset.
Its paper's live experiments were not reproduced. The IEEE verifier remains
unavailable, Phase 4 Linux/container execution remains unverified, and a
key-free distributable raw-evidence archive is not yet prepared. Novelty,
publication acceptance and production deployment are not established.

Raw local data: `artifacts/phase4-n30/{manifest,results,summary}.json`,
connection evidence beneath `runs/`, and separate posthoc outputs beneath
`artifacts/phase4-posthoc/n30-eligible-2026-12-07/`. These ignored paths are
local evidence, not a published artifact. Disposable setup keys must not enter
Git or an evidence archive. Analysis code: [README](../analysis/phase4/README.md).
