# Normal Windows Go exit-snapshot result

| Item | Recorded result |
|---|---|
| Workflow | [51037614640](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/51037614640), original source d5ab396b; failed strict acceptance as expected from the retained failures |
| Fixed population | 12 original normal requests; no repeated population |
| HTTP completion | 12/12 |
| Strict shutdown | 8/12; cases 05, 06, 10, 11 retain WinError 10054 |
| Target exit | Actual original target exit observed as zero in all 12 |
| Exit snapshots | Controller reports complete enumeration; saved metadata structurally usable in all 12, eight goroutines each |
| Pending cleanup at exit | No persistConn, TLS Close/closeNotify, or underlying connection Close stack in any saved snapshot |
| Original model | 157 original input hashes and golden invariants unchanged |

| Failed case | Exception recorded before exit-marker receipt (ms) |
|---|---:|
| 05 | 23.472 |
| 06 | 22.810 |
| 10 | 22.551 |
| 11 | 22.680 |

The target was stopped at os.Exit (os/proc.go:62), called by main.main. The pinned SDK control flow puts its actual process-exit syscall later in that function. At the saved stop, none of the enumerated goroutine stacks showed ongoing HTTP/TLS/socket cleanup. This is counterevidence to unfinished HTTP readLoop cleanup at main exit as the explanation for these observed failures. It is not a universal causal exclusion.

The endpoint exceptions were recorded about 22–24 ms before the controller wrote its exit-marker receipt. The receipt is captured after goroutine enumeration, while the target is still stopped. Both observations use runner UTC; these are not packet timestamps, no independent wall-clock adjustment monitor was captured, and debugger pauses can change scheduling. The data does not determine the physical reset-generation time.

No write marker was installed in this population. Absence of cleanup frames at exit does not establish the earlier notification write returned successfully, nor whether the peer received or processed it. The earlier three underlying-write/nil-error pairs were all clean shutdowns; they cannot be transferred to these four failed operations. The reset cause remains unassigned.

No target, endpoint, request, group list, build flag, deadline, socket option, strict assessment or frozen verdict was changed. No arguments, locals, keys, payload memory, variable writes or injected calls were requested. Complete saved raw output and the unchanged optimized target are retained outside Git; manifests bind their sizes and hashes.

Reproduce the offline evidence verification with `.venv-quality/bin/python docs/go-normal-shutdown/check_exit_snapshot.py`. A successful verifier exit means the saved records are intact; it does **not** mean strict model acceptance passed. The nine offline reader controls cover incomplete snapshots, duplicate/boolean identities, unavailable frames, missing exit markers, cleanup presence and timestamp ordering. No live requests are made by this verifier.

This review launched no new workflow or TLS batch and pushed nothing. No speculative client wait, extra retry, ignored error or weakened shutdown assertion was applied. Research paper work remains on hold.
