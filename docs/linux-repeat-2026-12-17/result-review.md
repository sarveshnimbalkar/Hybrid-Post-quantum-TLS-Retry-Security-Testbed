# Independent aggregate result review

Accepted within the frozen six-case, eleven-configuration Linux ARM64 container scope. Review used aggregate results, summaries, manifests and comparison outputs only; no per-run raw records or private keys were accessed. No model, source, measurements or paper were changed.

| Check | Independent result |
|---|---|
| Population | Summary complete=true; 1,980 expected/completed; CSV has 66 cells, each 30 attempts and 30 observations. |
| Failures | Execution, unknown execution, postprocessing and scenario failures all zero; comparison missing/error list empty. |
| Safety totals | CSV independently sums 1,680 PASS, 300 VIOLATION, zero INCONCLUSIVE. |
| Violation location | Configuration aggregates assign 150 each to go-narrow and java-narrow; none elsewhere. |
| Prediction disagreements | Exactly one CSV cell: drop/curl-retry, all 30 rows. Disagreements are retained, not silently corrected. |
| Input provenance | All eight comparison input SHA-256 values match current aggregate/manifests/invariants files, including original Windows and new Linux preregistration objects. |
| Output provenance | Both output checksum entries match; CSV digest also matches report provenance. |
| Repeat stability | All 66 summary series have n=30 and flake_count=0; each flake Wilson 95% upper limit is 0.1135133932 (11.35%). These are descriptive shared-host repeats, not independent-trial assurance. |
| Interpretation | Report explicitly calls comparison noncausal, confounds hardware/VM/runtime/time, rejects paired repeat indices and retains frozen original predictions. |

No aggregate inconsistency found. This accepts internal accounting and stated comparison scope; it does not establish independent ground truth, pure OS causation, universal absence of flakes, or stronger TLS security claims.
