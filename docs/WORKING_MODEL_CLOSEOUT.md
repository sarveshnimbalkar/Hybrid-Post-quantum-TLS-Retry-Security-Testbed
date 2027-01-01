# Local working-model closeout

**Authorized normal-cleanup repair and native Windows acceptance completed locally.** Native macOS, native Windows ARM64, and Windows x64 compatibility each pass strict normal shutdown 12/12 in the recorded configurations.

The remaining identified local runtime investigation is also complete. See the [current handoff](go-normal-shutdown/LOCAL_RUNTIME_CLOSEOUT.md) for the support-log correlation, retained limits and single offline verification command. The historical cold-start timeout has not been proven fixed.

A subsequently requested [instrumented cold-boot replay](go-normal-shutdown/COLD_REPLAY_RESULT.md) completed with a 4.986-second version pass, strict normal TLS 12/12 and zero trace loss. No failing run was reproduced. Its offline verifier includes the prior verification chain; the recorder-storage preparation failure is retained separately.

A further [fresh-install first-login retry](go-normal-shutdown/FRESH_REPLAY_02_RESULT.md) completed with a 6.365-second first version pass, strict normal TLS 12/12 and zero trace loss. The historical timeout remains unexplained; the failure-only dump helper was not exercised.

The requested [hardened three-boot retry](go-normal-shutdown/HARDENED_REPLAY_03_RESULT.md) also completed without reproducing the timeout: three version passes, strict normal TLS 36/36 overall, and zero trace loss. Every run is retained separately; no failing-run dump was produced.

A separate full amd64 Windows-kernel/process cohort also passes application and strict shutdown 12/12, with zero endpoint errors, under QEMU CPU emulation on this laptop. [Architecture scope and records](go-normal-shutdown/WINDOWS_AMD64_RESULT.md). Physical amd64 hardware remains untested.

| Scope | State |
|---|---|
| Recorded typing, audit, legacy cleanup and Vulture triage | Completed scope unchanged; see [current status](WORKING_MODEL_STATUS.md) |
| Portable setup and ordinary Java/socket/TLS checks | Existing native acceptance records retained for their tested configurations |
| Normal/default Go cleanup | Repaired locally in 5214d4bf: TLS notification, TCP send-half-close, TLS/TCP EOF and synchronized physical close |
| Local repair acceptance | Nine race-enabled cleanup tests; go vet; final macOS normal HTTP/strict shutdown 12/12; 11 application/schema contract checks |
| Windows / Intel macOS builds | Windows amd64/arm64 and macOS amd64 compile; native Windows ARM64 and Windows x64 compatibility each pass 12/12 strict shutdowns |
| Full amd64 Windows kernel/processes | Normal Go cohort passed 12/12 strict shutdowns on the settled one-vCPU emulated guest; initial 30-second version-startup failure retained with zero TLS requests |
| Fresh amd64 installer recovery and first login | Completed locally: three version launches passed the original 30-second timeout; native process/file trace complete with zero loss. [Capture](go-normal-shutdown/FIRST_LOGIN_RESULT.md) |
| Additional two-vCPU startup / normal TLS diagnosis | Reboot phase timings passed 3/3; unchanged strict normal TLS assessment passed 12/12 with zero endpoint errors. Original retained logs queried read-only. [Findings](go-normal-shutdown/PHASE_STARTUP_RESULT.md) |
| Historical Windows failures | All retained unchanged; exit-only workflow remains HTTP 12/12 and strict 8/12 |
| Verdicts, schemas, predictions and golden data | No changes; original 157 input hashes remain identical |
| Held unrelated behavior-changing proposals | T01, D03/D04 and R03/R04 remain outside active code |
| Research paper / publication | Paper on hold; no push or new workflow dispatch |

[Repair record](go-normal-shutdown/CLEANUP_REPAIR.md) binds the final source to its local observations, cross-build metadata and regression controls. The before-test demonstrates premature physical close, rather than claiming a Windows reset was reproduced on macOS. The remedy is limited to the newly authorized cleanup behavior; request, policy and result contracts remain unchanged.

[Native Windows acceptance](go-normal-shutdown/WINDOWS_NATIVE_RESULT.md) records the actual kernel, runtime and architecture scope. The x64 compatibility pass is not a native amd64-kernel claim. The authorized normal-cleanup work is complete for these tested configurations. No acceptance rule was weakened, no failed Windows observation was relabeled, and no original report was replaced.

The pending local installer recovery and first-login capture are now complete. The historical cold-start timeout was not reproduced and its cause remains unknown; no further production change was justified. Remaining limits are physical amd64 hardware verification, the unavailable original Windows installation, and the explicitly held behavior-changing proposals. These limits are retained rather than converted into completed fixes. Research paper work remains on hold and no changes were pushed.
