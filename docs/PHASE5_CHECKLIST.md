# Phase 5 engineering checklist

Baseline: `dfca90329a3f720ba08fbb8b91569514ff3b7075`. The only preexisting
untracked change was unrelated `design_draft.md`; preserve it. User authorized
starting Phase 5 on 2026-12-07 and selected MIT after an explanation. The user
subsequently authorized source publication following the final bug audit.
Preserve the separate commits; do not squash them. Raw evidence remains local.

EGM Combined routes the existing, explicit engineering roadmap to bounded
implementation components and fresh-context review. This is not a repeat
brainstorm or a claim that all EGM workflows ran.

- [x] Extract the active wire observer into `pqc_model/wire.py` before archiving
  legacy pilots; update actual loaders and runtime provenance source lists.
- [x] Archive legacy pilots and their tests under `archive/topic-selection/`;
  preserve frozen launch isolation and the strict legacy suite.
- [x] Move consent implementation to `contrib/recovery/`, retain a compatibility
  import and integrated tests, and fingerprint the actual implementation.
- [x] Add MIT license, citation metadata, contribution and security guidance.
- [x] Document real scenario-extension APIs and explicit experimental limitations.
- [x] Introduce pinned isolated Ruff/mypy tooling, formatter/linter gates and a
  gradual strict type-checking boundary with its exact coverage stated.
- [x] Add CI quality checks without claiming a new remote/container verification.
- [x] Rewrite the main README around the research tool, one-command demo,
  architecture, RQ-to-experiment map and measured limits.
- [x] Remove present-tense missing-document references and personal installation
  paths; retain immutable historical experimental records and their hashes.
- [x] Run relocation, quality and regression checks; independently review scoped
  changes and record actual failures, skips and unavailable checks.
- [x] Update Phase 5 status, architecture and evidence-based readiness scorecard.

Quality-tool dependencies are installed only into an ignored local virtual
environment. The Python interpreter used for lint/type tooling is separate from
the pinned TLS measurement interpreter; neither tool proves TLS capability.
No firewall, OS trust-store or persistent power-setting changes are in scope.
Original preregistration tags, manifests and recorded results are immutable.

## Layout migration evidence

The layout component used the TDD skill. Before implementation,
`C:/msys64/mingw64/bin/python.exe -B -m unittest pqc_model.test_layout pqc_model.test_suite_gate -q`
ran 13 tests with three failures and one error: missing contrib implementation,
active observer still loaded from the legacy path, absent contrib provenance,
and legacy discovery still expecting the old directory. These were observed
relocation failures, not seeded security findings.

After implementation, the same command plus `pqc_model.test_recovery_v1` ran
24 tests successfully. The strict `scripts/check_suite.py --legacy` gate ran
22 tests successfully, including the isolated frozen launcher, portable paths,
observer and evidence regressions. No assertion was removed. A full model gate
passed 330 tests with zero skips in 231.159 seconds before final formatting.
The final post-format gate passed 331 tests; see PHASE5_STATUS.md.

Move inventory: the five pilot/support modules and four tests moved together
from `topic-selection/` to `archive/topic-selection/`; the old observer bytes
were also copied into active `pqc_model/wire.py`. The archived observer remains
separate. Recovery consent moved from `pqc_model/recovery.py` to
`contrib/recovery/consent.py`, with only its policy import changed; the former
path is an export shim. Resolved Windows source and destination paths were
checked against the repository root before directory moves. Existing frozen
artifacts were not migrated or rewritten.

Active loaders now import the package observer. Fixture, demo and v3 source
fingerprints share `runtime_source_paths()`, including the contrib implementation
and package initializers. Legacy launcher snapshots retain their internal
`source/topic-selection/` names while reading inputs from the archive. Bootstrap
locates the nearest containing `pqc_model` package, preserving isolated frozen
execution. Present-tense fixture, recovery and package documentation links were
updated; historical audit references retain their original paths.

## Final local verification

Final core 331, archived legacy 22 and posthoc 19 tests passed with zero skips.
Ruff check/format passed on 94 files; strict mypy passed on the three declared
boundary modules. CFF metadata validated against the official 1.2.0 schema.
The actual MinGW Make quality target passed after its host-only portability
regression was repaired. Two fresh-context reviewers completed their assigned
runtime/layout and quality/documentation reviews. New remote CI, Docker build,
compatibility-cost measurements and research human gates remain explicitly open;
checking implementation items above does not claim those external results.
