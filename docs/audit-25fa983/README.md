# Independent audit and repairs

Audit date: 2026-12-02 (Asia/Calcutta). Baseline:
`25fa9834bee7e8eb8cee19b69aebef3b761c8b54`. The working tree was clean before
review. Three fresh-context reviewers examined runtime/lifecycle, evidence/model
semantics, and reproducibility/deployment. A fourth reviewer checked the repair
diff. This was a bounded audit, not proof that every possible defect is absent.

## Confirmed findings and fixes

| ID | Priority | Finding | Repair |
| --- | --- | --- | --- |
| A1 | P2 | Repeated Make invocations replace the shared Docker image-inspect file; an older run loses the bytes referenced by its metadata hash. This was reproduced in retained successful CI artifacts. | Every configured fixture/M1 run preserves the exact bytes in `container-image.raw.json`. Normal and pre-send policy-blocked operations include the snapshot in their manifest. CI verifies snapshot bytes, image ID and manifest hash for all 24 rows across repeated demos. |
| A2 | P2 | The optional frozen legacy launcher copied three files but omitted their new tool-discovery package dependency, causing `ModuleNotFoundError` without ambient PYTHONPATH. | Freeze/hash all five source dependencies in their package layout. An isolated child import test passes after the mutable original dependency is poisoned. This is an import test, not a new full legacy TLS experiment. |
| A3 | P2 | Diagnostic log-write errors disappeared during normalization: absent files had dangling paths, while truncated files were labelled present without their producer error. | Missing logs have null paths and unavailable manifest entries. Partial logs retain their actual-byte hash with partial state and the diagnostic reason. Availability survives subsequent attempts. Parsed metadata and other valid TLS witnesses remain usable; missing stdout alone does not manufacture a failed transfer. |

There is no demonstrated transport-policy bypass, plaintext leak or deployed TLS
vulnerability in these findings. Filesystem failures were deliberately injected;
the associated TLS transfers were real loopback controls. Regressions were run
before each correction and failed for the intended reasons. See the raw reviewer
records for exact commands, red/green results and coverage:
[runtime](runtime.md), [semantics](semantics.md),
[reproducibility](reproducibility.md), [repair refutation](refutation.md).

## Verification

| Scope | Before repairs | After repairs |
| --- | --- | --- |
| Windows model strict gate | 157 passed, zero skips, 43.634 seconds | 161 passed, zero skips, 38.992 seconds |
| Windows legacy strict gate | 21 passed, zero skips, 2.055 seconds | 22 passed, zero skips, 2.169 seconds |

Raw [before model](logs/windows-model-before.log),
[before legacy](logs/windows-legacy-before.log),
[after model](logs/windows-model-after.log) and
[after legacy](logs/windows-legacy-after.log) logs are retained. The model count
grew by two metadata-retention tests and two diagnostic-availability tests. The
legacy count grew by one frozen-dependency regression. No tests were removed,
disabled or weakened to obtain these results.

The [CI workflow](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/workflows/ci.yml)
checks the public Make commands on each push, rejects skipped tests in both
scopes, preserves two demo runs, compares their verdict tables and verifies their
per-operation metadata snapshots. The badge/job conclusion is the execution
status for the pushed source; the local results above do not stand in for Linux.

## Investigated limits and exclusions

The first timestamp mutation was initially described as a possible classifier
issue. Review did not establish a required cross-source timing envelope or a live
failure: v1 checks stream ordering but does not independently reconcile all
server/controller clock relations. It remains a documented offline validation
limit, not a repaired runtime defect. Normalized schema validation does not
authenticate arbitrary edited evidence against raw files.

The committed Phase 1 sample remains unchanged and identifies its earlier source
commit. It is historical evidence, not new measurements of these repairs.
Container identity remains explicitly unverified host attribution. Shared observer
code, one TLS stack, bounded scenarios, absent independent analyzers and later
research phases remain limitations rather than newly discovered bugs.

Reviews did not exhaust all thread interleavings, filesystems or TLS stacks, run
the entire optional frozen pilot, provision Windows Sandbox or establish public
production readiness. Combined audit, regression-first debugging and verification
were used; no native spec-to-code workflow or converged EGM loop is claimed.
