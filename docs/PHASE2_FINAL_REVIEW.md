# Phase 2 final local review

Reviewed the local Phase 2 working tree against `aa2372f` on 2026-12-02. This was a read-only implementation review except for this report. No push, GitHub change, CI execution, full-suite run, or new live TLS campaign was performed by this reviewer.

## Runtime, evidence and evaluator interaction

No new material defect was reproduced in the reviewed paths. The runtime freezes an explicit case configuration, collects observations without importing model predictions, assesses cumulative receipt before continuing, and closes services in its operation-level `finally`. The evaluator freezes the selected prediction rows and operation bindings before its first runtime call, distinguishes execution failure from mismatch, and compares per-attempt path, HRR, fault and cumulative result fields.

The HTTP 503 reference exception is confined to its explicit arm and checks the operation record, current attempt identity and completed ordinal. Production v1 continuation still returns only `_verified_zero`. Client offer reordering requires the exact authorized requested set; canonical requested-group membership validation remains in place. These are code-review conclusions, not a formal security proof.

The v2 server selects real TLS contexts and retains its lifetime accept counter across per-attempt capture resets. Failed handshakes increment that counter. Its second-context initialization failure closes the already-bound listener before reraising; the targeted regression below exercised this seeded failure. HRR evidence checks now correlate the final ServerHello group with an actual final ClientHello key share.

## Pruning and frozen manifest

Read `docs/model/README_V2.md` and `pqc_model/testdata/v2/expected.json`. The manifest explicitly describes a full prediction digest, not runtime evidence: 2,168 cases and 17,344 predictions at bound 3 / N=1. The pruning implementation retains direct HS prefixes when the transition leaves the server classical, where a refusal can permit recovery. Review found its ordinal-based transition calculation consistent with reachable prefixes: every earlier reached nonblocked token has one accepted TCP connection under the stated model assumptions; blocked prefixes stop the operation.

As an additional model-consistency check, enumerated all raw words through bound 3 at N=1,2,3,4 and checked every pruned word across both policies and all four prediction arms. None had a reachable last attempt. Kept counts were 2,168 at N=1 and 2,176 at N=2,3,4. This check uses the predictor and therefore does not independently reproduce its TLS assumptions.

## Targeted verification

Ran using `C:/msys64/mingw64/bin/python.exe`:

```
-m unittest pqc_model.test_model_v2 pqc_model.test_evidence_v2 pqc_model.test_evaluate_v2 pqc_model.test_wire_v2 pqc_model.test_runtime_v2_cleanup
```

Result: 34 tests passed (3.154 seconds reported by unittest). These include offline transcript/lifecycle mutation checks, reference retry behavior, frozen manifest tampering, comparator mutations, wire parser checks, model hash/count checks, and the seeded constructor cleanup failure. No source files were changed by this reviewer.

## Limits

The existing nine-row Windows live campaign was reported by the parent reviewer, not rerun here. No independent TLS stack comparison, full finite live campaign, Docker run or CI run was established by this review. A clean targeted review does not establish absence of all defects or validate research novelty.
