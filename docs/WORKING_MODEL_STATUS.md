# Working model completion status

This status separates completed engineering from unresolved observations.
Research paper work remains on hold. Existing behavior, verdicts, schemas,
predictions and golden values remain frozen.

| Work | Status and record |
| --- | --- |
| Typing, audit and safe legacy complexity cleanup | Completed recorded scope: 60 production modules strictly typed; four legacy modules have maximum Radon complexity <=15. [Acceptance](legacy-cleanup-2026-12-19/README.md) |
| Vulture review | All 63 candidates triaged; no safe production deletions under the behavior/API freeze. [Ledger](vulture-triage-2026-12-19/README.md) |
| Windows/macOS setup, paths and discovery | Passed native runner checks, paths with spaces/Unicode, repeated setup and managed environment checks. [Acceptance](portable-setup/README.md) |
| Ordinary Java/socket interoperability | Both directions passed on laptop macOS and hosted Windows/macOS. [Acceptance](platform-checks/README.md) |
| Ordinary Java/Python TLS interoperability | Six normal exchanges passed on each tested native platform. [Acceptance](normal-native-tls/README.md) |
| Existing Java, Go and curl normal requests | Three requests per client passed on each tested platform; all original client sources unchanged. [Acceptance](existing-clients-normal/README.md) |
| Windows Go shutdown diagnosis | Exit-only run: HTTP 12/12; strict 8/12, with four reset failures retained. All 12 saved snapshots report complete enumeration and show no ongoing HTTP/TLS/socket cleanup at os.Exit. Pending cleanup at main exit is not supported for these failures; notification completion in a failed operation and the reset cause remain unresolved. No repair applied. [Exit review](go-normal-shutdown/EXIT_RESULT.md) |
| Held behavior-changing proposals | T01, D03/D04 and R03/R04 remain outside active code under the exact-behavior requirement. They are not completed fixes. [Limits](legacy-cleanup-2026-12-19/README.md) |
| Original Windows installation | Unavailable; its historical environment/failure cause cannot be reconstructed from current runner passes. |

The engineering records support the tested configurations, not universal support
for every OS/runtime combination. The earlier pinned 405-test checkpoint is
historical; the isolated platform additions did not rerun experimental studies.
No failed shutdown has been converted into PASS or hidden by a later clean run.

Remaining functional work is the Windows Go close-cause diagnosis and any
subsequent explicitly reviewed behavior change. A connection-visible Windows
trace establishes reset direction and execution context. The Go close caller
and local write completion have been observed in separate normal-request
populations. Exit-only snapshots now reproduce four failures
without pending cleanup at main exit. Those observations do not establish write
completion in a failed operation. No repair has been validated within the
behavior freeze; no new batch or speculative change was made during the local closeout.
These limits prevent an honest claim that every remaining issue is fixed.
