# Phase 5 final bug audit

Audited snapshot: `4a6b275`, after the separate layout, quality and documentation
commits. The user authorized bug checking, confirmed repairs and source push.
The unrelated draft and all generated evidence remain excluded from publication.

## Findings and disposition

No additional actionable functional regression was reproduced in the inspected
Phase 5 scopes. One documentation drift was confirmed: the reproduction guide
still described two strict suites, while `make test` executes core, archived
legacy and posthoc analysis. That sentence now names all three. The guide also
clarifies that the Windows PowerShell Test mode runs the core gate; the two
additional flags are required there for the same coverage as `make test`.

Publication authorization wording was updated without changing historical
experiment records. No source fix was invented solely to make the audit appear
productive. This is bounded review evidence, not a guarantee of zero bugs.

## Fresh checks

| Check | Actual result |
| --- | --- |
| Strict core suite | 331 passed, no skips, 100.655 seconds |
| Strict archived legacy suite | 22 passed, no skips, 7.729 seconds |
| Strict posthoc suite | 19 passed, no skips, 0.294 seconds |
| Actual host quality target | Passed Ruff lint, format check on 94 files, strict mypy on 3 modules |
| CFF metadata | Revalidated against retained official 1.2.0 schema |
| Historical Phase 4 outputs | Original results/summary SHA-256 unchanged |

Complete test logs and verification metadata remain local under
`artifacts/phase5-final-audit/`. Local quality dependencies are isolated and not
committed. No original acquisition was rerun, relabelled or replaced.

## Independent reviewer coverage

Runtime reviewer checked loaders, shared source paths, recovery class identity,
frozen-child isolation and archive portability. Active observer AST matched its
baseline, and consent logic differed only by its moved policy import. It ran 37
focused package tests, four portable-path tests and one frozen-launch test.
That selection included localhost controller/demo fixtures despite an initially
offline-only assignment; no external target or new campaign was used. Those
focused counts overlap the full-suite totals above and must not be added to them.

Build reviewer checked Make default/native/Docker goal selection, UID/GID
handling, Compose isolation, strict discovery and CI failure propagation. A
deliberately failing replacement quality command stopped Make at its first step.
The reviewer independently passed all 19 analysis tests. Both reviewers were
fresh-context agents; neither modified source, history or experiment records.

The new remote workflow and updated Docker build were not executed by this
local audit. Their outcomes must be checked separately after publication.
Existing research gates remain open in [Phase 5 status](PHASE5_STATUS.md),
[human TODO](HUMAN_TODO.md) and [limitations](../limitations.md). Publication
preserves the separate commits; no squash, force push or release tag is needed.
