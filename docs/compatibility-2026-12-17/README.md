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

Formal N=30 acquisition is pending. Do not report the smoke as the formal study.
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
Full measurement commands, source tag, exclusions and results will be added
after acquisition. Windows-specific root cause remains unresolved. Paper work,
publication, pushes and all held classifier-behavior proposals remain on hold.
