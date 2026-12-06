# Phase 3 component 1: real-client configuration and preflight

Baseline: `41c631db277d591fea9a36764d6c32353fbc8ff6`.
Existing unrelated draft: `design_draft.md` (untracked, preserve).
Authorization: user explicitly requested coding, checking, debugging, testing and
scanning locally on 2026-12-03; no pushes. Switch from design-only workflow to
bounded EGM Lite implementation. This is one Phase 3 component, not the entire
three-stack experiment.

- [x] Create `pqc_model/clients_v3.py`: named curl retry configurations, safe
  loopback-only argument construction, bounded version-only tool inventory.
- [x] Create `pqc_model/test_clients_v3.py`: reject unsafe inputs before spawning,
  preserve request bytes and distinguish configured retries from observed ones.
- [x] Create `docs/PHASE3_STATUS.md`: usage, current scope, prerequisites and
  incomplete three-stack acceptance, plus actual test results.
- [x] Fresh-context diff review of these files under the bundled EGM persona.
- [x] Run focused and full strict suites; preserve failed experiments honestly.

No behavior predictions, empirical retry results or admitted independent stacks
are fabricated. Inventory checks execute version commands only. The live campaign
must separately verify groups and link each connection, freeze and locally commit
predictions before execution. Local probe output belongs under ignored artifacts.

### Deferred empirical tests and boundaries

- Third-party offered/negotiated group probes and multiple-connection runtime.
- Two additional independent TLS implementations; no dependency installs here.
- Phase 3 predictions, matrix and headline results; no live retry claim here.

---
### Assumption lifecycle

- `[UNVERIFIED]`: version presence is not group capability or stack independence.
- No external capability assumption is treated as an admitted client.

## Verification and review

Fresh-context EGM codebase-details reviewer returned [LGTM] with no material
findings in the scoped files; read-only static review, not empirical certification.
Focused suite: 7 tests, 0.023s, OK. Full strict suite: 214 tests, 76.309s,
OK, zero skips. Legacy suite: 22 tests, 2.807s, OK, zero skips.
Raw local records: artifacts/phase3-red.log, phase3-green.log, phase3-suite.log,
phase3-legacy.log and phase3-inventory.json. No production v1/v2 sources or
frozen fixtures changed; HEAD remains the Phase 2 commit. No commits or pushes.

Next bounded component: live group capability probes and a multi-connection
runner. The overall Phase 3 acceptance remains unmet; no retry outcomes were
measured by the new component.

## Phase 3 completion scope â€” authorized 2026-12-03

User now explicitly authorizes all remaining Phase 3 coding, debugging, testing
and checking; NO PUSH. Existing component source files remain uncommitted.

- [x] Create `pqc_model/runtime_v3.py`, `evaluate_v3.py` and corresponding tests:
  one invocation can produce multiple correlated TCP sessions, with per-session
  event faults, capability switching, original policy and immutable payload.
- [x] Create `evidence_v3.py` and mutation tests: operation-level assessment
  across sessions; missing linkage remains inconclusive.
- [x] Create `clients/go/`, `clients/java/` and adapter tests/guides: pinned Go
  crypto/tls and Java JSSE implementations, disposable private toolchains under
  ignored artifacts, group control and verified capability admission.
- [x] Extend `clients_v3.py` for actual safe curl invocation via owned config
  stdin; preserve the existing v1/v2 transport contracts.
- [x] Create `pqc_model/testdata/v3/predictions.json` and locally commit ONLY
  that preregistration before behavior campaigns, as the original research plan
  requires. This local research commit is not permission to push anything.
- [x] Add sample/runtime provenance, matrix, mismatch report and README usage
  to Phase 3 docs. Preserve failures and exclusions.
- [x] Run real group probes, matched client campaigns, strict regression suites
  and fresh-context scoped implementation review. Report empirical limitations.

The earlier draft remains unapproved design context, not authority to claim
implemented architecture. Explicit coding authorization takes precedence over
design-only pauses. Original synthetic-only/loopback/evidence rules still apply.

## Final local outcome — 2026-12-06

All scoped Phase 3 modules, three stack adapters, six-case/eleven-configuration
campaign and supporting documentation are implemented. Additional scoped fixes:
`execution_v3.py`/tests, curl DLL pinning, and bounded Windows progress writes.
Final tests: 270 model +22 legacy, zero skips. Final campaign:66 rows, zero
execution/scenario/inconclusive failures, one preserved model mismatch. Strict
gate rejected that mismatch as designed; this is not a clean release claim.
Read docs/PHASE3_RESULTS.md and PHASE3_AUDIT.md. Earlier partial/failing runs
remain in docs/phase3-verification. All local Git history remains unpublished;
no firewall/security-rule changes were made.

Active workflow handoff: EGM Lite scoped implementation, verification and fresh
review complete; model mismatch reported rather than expectations rewritten.
Phase 4 remains future work. No authorized push is pending.
