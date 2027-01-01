# Working model completion status

This status separates completed engineering from unresolved observations.
Research paper work remains on hold. Verdict logic, schemas, predictions and
golden values remain frozen. The explicitly authorized normal Go connection
cleanup is repaired and validated on macOS, native Windows ARM64, Windows x64
compatibility, and a full amd64 Windows kernel with CPU emulation on this laptop.

| Work | Status and record |
| --- | --- |
| Typing, audit and safe legacy complexity cleanup | Completed recorded scope: 60 production modules strictly typed; four legacy modules have maximum Radon complexity <=15. [Acceptance](legacy-cleanup-2026-12-19/README.md) |
| Vulture review | All 63 candidates triaged; no safe production deletions under the behavior/API freeze. [Ledger](vulture-triage-2026-12-19/README.md) |
| Windows/macOS setup, paths and discovery | Passed native runner checks, paths with spaces/Unicode, repeated setup and managed environment checks. [Acceptance](portable-setup/README.md) |
| Ordinary Java/socket interoperability | Both directions passed on laptop macOS and hosted Windows/macOS. [Acceptance](platform-checks/README.md) |
| Ordinary Java/Python TLS interoperability | Six normal exchanges passed on each tested native platform. [Acceptance](normal-native-tls/README.md) |
| Existing Java, Go and curl normal requests | Three requests per client passed on each tested platform; all original client sources unchanged. [Acceptance](existing-clients-normal/README.md) |
| Windows Go shutdown diagnosis / repair | Cleanup repair 5214d4bf validated: final native macOS strict 12/12; native Windows ARM64 strict 12/12; Windows x64 compatibility strict 12/12. Zero shutdown errors in these cohorts; historical failures retained. Nine race-enabled cleanup controls pass. [Native acceptance and scope](go-normal-shutdown/WINDOWS_NATIVE_RESULT.md) |
| Full amd64 Windows normal Go verification | Completed locally: separate one-vCPU and two-vCPU cohorts each passed application and strict shutdown 12/12 with zero endpoint errors under QEMU CPU emulation. Earlier zero-request startup failure retained. Physical amd64 hardware remains untested. [Original cohort](go-normal-shutdown/WINDOWS_AMD64_RESULT.md), [two-vCPU cohort and verifier](go-normal-shutdown/PHASE_STARTUP_RESULT.md) |
| Windows amd64 installer recovery / first-login trace | Completed locally: fresh installed-Windows first-login launches passed 3/3 (8.066s, 0.498s, 0.441s), unchanged 30-second timeout, zero trace loss, pinned payload unchanged. Historical timeout not reproduced; its cause remains unknown. No additional production change justified. [Result and offline verifier](go-normal-shutdown/FIRST_LOGIN_RESULT.md) |
| Additional cold-start investigation | Completed bounded local study: explicit process-creation/output-wait timings passed 3/3 after reboot; original event logs queried read-only. No Go-specific event or reproduced failure established a cause. No further production repair justified. [Findings and limits](go-normal-shutdown/PHASE_STARTUP_RESULT.md) |
| Final retained-evidence inventory | Completed without access errors: no Go crash dump/WER report in checked locations; Defender support-log scan correlation captured and verified. Historical cause remains unknown. [Current local handoff and single verifier](go-normal-shutdown/LOCAL_RUNTIME_CLOSEOUT.md) |
| Requested instrumented cold-boot replay | Completed one valid workload: version exited 0 in 4.986s; normal TLS strict 12/12; 13 Go starts/exits all 0; zero trace loss. Timeout did not recur, so no failing-run trace was captured. Earlier recorder-storage failure preserved separately. [Replay record and verifier](go-normal-shutdown/COLD_REPLAY_RESULT.md) |
| Fresh-install first-login retry | Completed on a newly installed amd64 guest: first version exited 0 in 6.365s; strict normal TLS 12/12; all 13 Go exits 0; zero trace loss. Timeout not reproduced; failure-only dump branch remains unexercised. [Result and verifier](go-normal-shutdown/FRESH_REPLAY_02_RESULT.md) |
| Capture mechanism hardening | Fixed diagnostic exception masking; six mocked handler tests pass; Windows healthy-control dump and invalid-PID error reporting validated after normal TLS 12/12. Naturally failing Go capture remains unobserved. [Scope and physical requirements](go-normal-shutdown/CAPTURE_VALIDATION_RESULT.md) |
| Hardened startup retry batch | Three ordinary cold boots completed: startup 6.214s / 6.458s / 6.539s; strict normal TLS 36/36 overall; 39 Go exits 0; zero trace loss. Historical timeout not reproduced. [Batch records and verifier](go-normal-shutdown/HARDENED_REPLAY_03_RESULT.md) |
| Held behavior-changing proposals | T01, D03/D04 and R03/R04 remain outside active code under the exact-behavior requirement. They are not completed fixes. [Limits](legacy-cleanup-2026-12-19/README.md) |
| Original Windows installation | Unavailable; its historical environment/failure cause cannot be reconstructed from current runner passes. |

The engineering records support the tested configurations, not universal support
for every OS/runtime combination. The earlier pinned 405-test checkpoint is
historical; the isolated platform additions did not rerun experimental studies.
No failed shutdown has been converted into PASS or hidden by a later clean run.

The identified local verification and evidence-review tasks are complete. The
[current handoff](go-normal-shutdown/LOCAL_RUNTIME_CLOSEOUT.md) separates that
completed work from historical uncertainty and hardware/access limits; earlier
checkpoint files remain records of their own stage.

The authorized normal-cleanup repair and its local native Windows validation
are complete for the recorded configurations. The earlier x64 compatibility run
used an ARM64 kernel. A separate full amd64-kernel/process cohort now passes on
this laptop with QEMU CPU emulation; it is not a physical amd64 hardware test.
Historical failures remain unchanged; finite acceptance is not universal OS or
cryptographic assurance. No original verdict, schema or golden data changed.
