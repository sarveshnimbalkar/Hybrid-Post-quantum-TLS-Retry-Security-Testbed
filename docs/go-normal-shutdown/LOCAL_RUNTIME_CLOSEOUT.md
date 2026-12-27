# Final local runtime diagnosis handoff

The remaining identified local diagnostic work is complete. The working model passes its recorded normal platform/TLS checks, including separate one-vCPU and two-vCPU full amd64 Windows cohorts under CPU emulation. The historical first-install version timeout remains an unreproduced observation with an unknown cause. It is not a proven fixed defect or an active installer task.

| Completed local work | Evidence |
| --- | --- |
| Normal Go cleanup repair | Recorded strict 12/12 cohorts on macOS, native Windows ARM64 and Windows x64 compatibility; race-enabled repair controls retained |
| Full amd64 normal TLS | One-vCPU and two-vCPU cohorts each passed strict 12/12 with zero endpoint errors |
| Installer recovery / first-login trace | Complete; 3/3 ordinary version launches passed, original 30-second timeout, zero trace loss |
| Reboot phase timings | Complete; 3/3 passed, process-creation and output-wait intervals separated |
| Retained Windows event history | Queried read-only, with query bounds and counts retained |
| Retained crash/report/support evidence | Elevated read-only inventory completed without access errors; context snapshot saved and hashed |
| Current offline verification | One entry point checks the new records and follows the prior normal TLS/frozen-model verifier chain |

The retained inventory checked the current validation account's CrashDumps directory, Windows Minidump, WER ReportArchive/ReportQueue, Go prefetch metadata and Defender support logs. The dump directories were absent. One queued WER report was read, with no Go match. Go prefetch metadata existed but does not establish the historical failure's execution state. No Go dump or Go WER report was found in these checked locations.

One support-log entry is new evidence: at `2026-12-24T08:21:56.241Z`, Defender recorded `ExpensiveFile:Scan time` for the exact `F:\pqc-native\bin\go-amd64.exe` path, with `5750 units`. The adjacent context contains a cloud-report request starting at `08:21:56.127Z`, returning `hr=0x80072ee7 httpcode=451`, and ending at `08:21:56.244Z`. No external request was initiated by this investigation; these are historical log entries. The VM has no network interface.

This establishes contemporaneous Defender activity around the inferred original launch window. The log does not define the time units, show the Go process wait state, or account for the timeout interval. The scan and cloud-report context therefore support correlation, not a proven explanation for TimeoutExpired. No protection setting, exclusion, cloud policy, clock or timeout was changed. No production repair was justified by this evidence.

The full support snapshot stays private. Its hash, encoding, source-bound capture metadata and selected context are in [retained-startup-inventory](retained-startup-inventory/). Capture read strict UTF-16 successfully. The selected context was regenerated from the snapshot and compared byte-for-text against the saved record. Both read-only inventories ran zero Go commands and zero TLS requests. The temporary diagnostic CD was removed and all VMs are stopped.

| Evidence limits retained | Consequence |
| --- | --- |
| No contemporaneous process trace/dump from the historical timeout | Exact cause remains unknown; successful later runs cannot recover it |
| Apple Silicon host with amd64 CPU emulation | Physical amd64 Windows verification requires actual hardware |
| Original other-device Windows installation unavailable | Its exact environment cannot be reconstructed from laptop passes |
| Held behavior-changing proposals T01, D03/D04, R03/R04 | Remain unapplied under the behavior-preservation requirement |

There is no pending local installer, startup-capture, TLS acceptance or evidence-review task in this handoff. Reopen the historical timeout if a new normal-run failure or contemporaneous diagnostic record appears. The limits above remain visible; no failure was converted into PASS. Research paper work remains on hold, and nothing was pushed.

Verify the saved records without executing a client or network request:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_local_closeout.py
```

An optional argument supplies the private `support-log.bin` snapshot for SHA-256, line-count and context-regeneration checks. Verdict logic, schemas, predictions and golden hashes remain unchanged. The earlier acceptance documents remain historical records of their stated cohorts.
