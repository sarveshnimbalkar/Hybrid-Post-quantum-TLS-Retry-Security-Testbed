# Windows amd64 startup investigation

The initial fresh-install timeout was not reproduced on the existing, settled two-vCPU guest. Three predeclared ordinary Go `--version` launches all passed with the unchanged 30-second timeout. This establishes that two vCPUs alone do not reproduce the failure in this configuration; it does not establish the original failure's cause.

| Two-vCPU launch | Exit | Monotonic elapsed | Guest wall elapsed | Uptime at start |
| --- | --- | --- | --- | --- |
| First launch after this boot | 0 | 4.802 s | 4.802 s | 228.796 s |
| Second launch | 0 | 0.149 s | 0.149 s | 233.609 s |
| Third launch | 0 | 0.151 s | 0.151 s | 233.781 s |

Guest uptime-clock deltas also agreed within timer resolution. All stderr files are empty. The version output matches the earlier one-vCPU inventory exactly. No GOMAXPROCS or GODEBUG override was present, no deadline was extended, and no TLS request was issued. The predeclared conditional initialization-trace probe was not triggered because none of the plain probes failed.

The recorded first-launch overhead is consistent with startup work or caching, but these records do not identify a particular loader, Defender, Go initialization or scheduling cause. The original failed launch had no equivalent uptime/initialization instrumentation. A controlled fresh-install comparison with that instrumentation is still needed to isolate its cause; it was not started in this usage window. No production fix is justified by the present evidence.

The exact original bundle/controller inputs and repaired executable are unchanged. The full amd64 Windows kernel and processes ran with CPU emulation on this Apple Silicon laptop. A minimal WinPE preparation script copied a self-removing startup command; probes ran only after login to installed Windows. The guest shut down after preserving the results. Original startup-failure records and the completed twelve-request normal TLS cohort remain untouched.

Run `.venv-quality/bin/python docs/go-normal-shutdown/check_windows_cold_start.py` to verify hashes, source/binary bindings, the three launches and the prior acceptance/frozen golden hashes without launching any client. Research paper work remains on hold; no push or remote workflow dispatch occurred.
