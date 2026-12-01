# Phase 0 problem resolution

Rechecked 2026-12-01 against baseline findings and source commit `1157a98`, then repaired the confirmed residual defects. Historical baseline logs remain unchanged. This report closes the reproduced baseline runtime problems; it does not close the later research/deployment phases.

## Findings and disposition

| Baseline finding | Current disposition |
| --- | --- |
| 1. Windows tool defaults | Core curl/OpenSSL discovery was already fixed. This repair removes the PowerShell Python installation-path default; explicit `-Python`, `PQC_PYTHON`, or PATH selects it. Historical pilots and the optional Windows Sandbox template retain platform-specific paths; their cleanup belongs to later portability/archive work. |
| 2. Archived Windows CA paths rejected on Linux | Already fixed: offline lexical cross-platform validation; live native path and trust-byte checks remain. Fresh Linux tests pass. |
| 3. Missing tools can produce skipped tests with successful exit | Strict gate already rejects skips. PowerShell Test now invokes that gate. Controlled skipped-test reproduction changed from exit 0 to exit 1, using both explicit and environment interpreter selection. |
| 4. Model test command excludes legacy tests | Explicitly scoped in guides. Both legacy modules separately executed on Windows and Kali: 17 tests passed on each. No claim that the model-only command includes them. |
| 5. Observers share code and assumptions | Accurate research limitation, retained explicitly. Their agreement does not establish independent reproduction. Independent observer implementation is Phase 4. |
| 6. Unsafe fallback is seeded | Accurate positive-control design. Label retained; not presented as a discovered deployed vulnerability. Real client arms are Phase 3. |
| 7. Campaign CLI ignores disagreement/mismatches | Fixed. Any execution failure, model mismatch or observer disagreement returns failure. Expected seeded violations alone remain acceptable. New regression first failed for both ignored counters, then passed. |
| 8. Documentation/count drift and omitted evidence | Historical snapshots labelled; bundled evidence links and publication descriptions corrected; stale unsupported campaign references removed from simple guide. Current counts recorded below, separately from original 127-test baseline. |
| Additional cleanup defect found during read | Fixed: initialization attempts both cleanup actions, preserves failure/exception state, and rejects setup after failure. Red regression: two failing resource subtests before fix; independent rereview checked five False/exception probes after fix. |

## Fresh verification after all source repairs

| Environment/scope | Result | Evidence |
| --- | --- | --- |
| Windows model strict gate | 148 passed, zero skips, 48.794 seconds, exit 0 | [raw output](phase0-recheck/windows-tests.log) |
| Kali model strict gate | 148 passed, zero skips, 46.938 seconds, exit 0 | [raw output](phase0-recheck/pqc-phase0-tests.log) |
| Windows legacy tests | 17 passed, zero skips, 0.042 seconds, exit 0 | [raw output](phase0-recheck/windows-legacy.log) |
| Kali legacy tests | 17 passed, zero skips, 0.229 seconds, exit 0 | [raw output](phase0-recheck/pqc-phase0-legacy.log) |

There are 165 test methods across those two scopes per platform, not 165 model tests. [Per-model-module counts](phase0-recheck/module-counts.json) sum to 148. The count increased from 145 by two CLI regression methods and one cleanup regression method. The old 97/127 figures describe older coverage, not current HEAD.

Independent reviewers recorded [runtime findings and repair checks](PHASE0_RUNTIME_RECHECK.md), [documentation and semantics](PHASE0_DOCS_RECHECK.md), and [source/test coverage plus cleanup red/green](PHASE0_SOURCE_COVERAGE.md). The coordinator additionally read all of tls_server.py, toolchain.py, deployment configuration and current build/CI files. Combined source coverage spans current production and test Python bodies plus legacy pilots and guides; large generated case/prediction JSON fixtures were structurally validated through their manifest/count/hash tests rather than manually inspecting every repeated row. This is not a claim of exhaustive bug detection.

## Remaining boundaries

Docker/CI execution, independent TLS stacks/observers, HTTP503/capability-change extensions, repeated research study and prior-art novelty gates are later-phase work. The Windows Sandbox template is installation-specific and unverified on this Home edition; it is not an active firewall. No production-readiness or zero-defect claim follows from these passing tests. No tests were deleted or disabled to obtain these results.

The combined audit ran independent bounded review, root-cause reproduction, regression-first repairs and fresh verification. It did not run a native spec-to-code agent workflow or a converged EGM multi-round review loop. No subjective score is substituted for the evidence above.
