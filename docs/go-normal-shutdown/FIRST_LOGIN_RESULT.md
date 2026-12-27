# Fresh Windows amd64 first-login result

The pending installer recovery and first-login capture completed locally. The same two-vCPU VM recovered past its earlier setup-platform stall, installed Windows, completed account preparation, and ran its automatic first-login diagnostic. Its prior RAM-only pause had been lost while stopped; this was an installer restart, not a restored memory snapshot. The first installed-Windows login was left uninterrupted.

| Ordinary version probe | Exit | Timeout | Elapsed | Before process-start event | Recorded process lifetime |
| --- | --- | --- | --- | --- | --- |
| First executable launch | 0 | No | 8.066470 s | 7.649640 s | 0.393309 s |
| Second launch | 0 | No | 0.497541 s | 0.008476 s | 0.414344 s |
| Third launch | 0 | No | 0.441383 s | 0.008962 s | 0.386942 s |

All probes used the unchanged 30-second timeout, original Go binary, default runtime environment, full amd64 Windows kernel/process identity, and two emulated CPUs. This was version-only diagnosis: zero TLS requests. It supplements the existing normal TLS acceptance; it does not replace or enlarge that cohort.

The native recorder used no recorder subprocess before Go. All recorder API calls and Windows tracerpt decoding succeeded. Kernel-Process recorded 22,547 events and Kernel-File recorded 128,381 events. The three Go starts, image loads, image unloads and exits are present, with one Python parent. Event loss and buffer loss were zero, and the bounded circular file did not wrap. Coverage is process/thread/image and file events, with no sampled CPU stacks.

The 52-file integrity check runs before the probes and reads the binary. This is the first executable launch at first login, not a claim of an untouched file cache. Recorder startup, manifest verification, and the Go probe have distinct timing windows. File accesses during the pre-start interval are observations, not proof that any specific scanner, loader or service caused the delay.

The historical 30-second timeout was **not reproduced**. Its cause remains unknown; neither this pass nor the earlier later-login pass proves that the original failure is fixed. No additional production repair, retry, timeout extension or policy change was justified by this capture. Historical failures remain intact. Physical amd64 hardware remains untested on this Apple Silicon laptop.

Curated records, executed helper sources and raw-capture hashes are in [windows-amd64-first-login](windows-amd64-first-login/). Raw ETL/XML and installer logs remain private outside the repository. Recheck the saved records and the earlier frozen-model/acceptance chain with:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_first_login_trace.py
```

An optional argument supplies the private collected-first-login directory for byte-size and SHA-256 verification of every saved raw capture, followed by regeneration and comparison of provider counts and filtered Go process/file events from the authenticated Windows XML. This verifier executes no client or TLS request. Verdict logic, schemas, predictions and golden hashes are unchanged. The research paper remains on hold; nothing was pushed.
