# Saved working-model handoff

User boundary: continue technical work until the five-hour account window has
20% remaining, then save. Paper writing stays on hold. Exact behavior preservation
is mandatory; earlier malformed-input verdict fixes remain proposals only.

| Saved area | State |
| --- | --- |
| Git | Module-sized local commits on transfer/mac-2026-12-14; no push, publish, signing or tag changes |
| Core refactors | Comparator, execution, evaluator, runtime, controller, curl adapter, fault relay and plaintext server characterized and independently reviewed |
| Strict live verification | 405 tests pass with zero skips in pinned Linux ARM64 containers |
| Offline audit | 26 tests, 45 coverage controls, both 90% classifier gates and 3/3 mutation kills pass |
| Golden | All 66 + 1,980 saved rows and 27,466 hashes reproduce; expected values unchanged |
| Source-only check | Git archive without local raw evidence passes Ruff, formatting, eight-module mypy and default offline audit |
| Integrity | Accepted final-audit source hashes match current source/control files; Linux build inputs unchanged and six output digests verified |
| Linux clients | Go 1.27.4 tests/vet/race pass; JDK 25.0.5.0.3 passes 29 assertions and four CLI tests |
| Capabilities | curl, Go and Java H/C admissions pass; runtime/evidence binding validation passes |

Operational entrypoints from the outer Mac workspace:

```sh
./project.sh quality
./project.sh test
./project.sh audit
./project.sh phase3-build
```

Repository entrypoints and archive preparation are documented in
`docs/LINUX_ARM64_CLIENTS.md`. The accepted existing build is
`artifacts/phase3-linux/verified-2026-12-16/`; its capabilities are under
`artifacts/phase3-linux/capability-verified-2026-12-16/`. Earlier validation builds
and probe records are separate and were not overwritten. The main report and
verification.json contain the actual commands/counts, scope and exceptions.

On resume:

1. Read docs/AUDIT_RESUME.md and this file, inspect Git status and saved source
   hashes, and check the account's five-hour budget before making edits.
2. Keep behavioral proposals held. Security/lifecycle/enumeration reviews in
   reviews/ distinguish confirmed reproductions, validation differences, local
   operator boundaries and unverified suspicions. No global security or complete
   branch-coverage claim is justified.
3. Plan the full Linux N=30-per-cell repeat validation with a fresh, separately
   frozen and locally committed manifest. Do not treat six capability controls
   as that study or edit historical predictions to match new observations.
   Review the existing Windows-specific freeze description/idle-sleep metadata
   before a Linux research campaign; do not silently misdescribe its execution.
4. Investigate historical Java Windows timeout/fault-trigger causes using
   appropriately instrumented, separately versioned diagnostics. Linux admission
   success alone does not identify a Windows OS/socket cause.
5. Compatibility false-block and guard-cost measurements remain separate
   technical experiments requiring N>=30 per declared cell and uncertainty
   reporting. Related research/human approval gates remain open; do not write
   the paper or publish anything merely because engineering gates pass.

Preserve original hashes, schemas, thresholds, predictions, reports and partial
trials. No new dependency installation is needed to run the completed checks on
this Mac. Untracked historical transfer logs/coverage databases are retained and
must not be swept up by an indiscriminate clean or git add.
