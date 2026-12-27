# Second instrumented reproduction: fresh Windows first login

The retry used a newly installed full amd64 Windows guest to get closer to the original first-install failure. Its automatic first-login workload completed, and the historical timeout did **not** recur. A successful-run process/file trace was saved. No failing-run trace or timeout dump was produced.

| Observation | Actual result |
| --- | --- |
| VM | New x86_64/q35 guest; default CPU; two emulated CPUs; 6 GiB RAM; no network interface |
| Installation | New blank 64 GiB system disk; pinned local Windows evaluation media; original unattended template with isolated account and launcher |
| Declared workload | One first-execution version preflight, then twelve ordinary TLS requests |
| Version exit / timeout | 0 / none; original 30-second timeout |
| Version total / process creation / after creation | 6.364613 / 6.097782 / 0.261031 seconds |
| Normal TLS application / strict shutdown | 12/12 / 12/12; endpoint errors 0 |
| Go starts / exits | 13 / 13; every exit code 0 |
| Kernel-Process / Kernel-File events | 33,029 / 181,409 |
| Recorder APIs / tracerpt | All API statuses 0; decoder exit 0 |
| Events lost / buffers lost / wrap | 0 / 0 / none |
| Raw ETL | 31,195,136 bytes; private |

The same client executable, 52-file pinned bundle, current localhost certificate, original endpoint and assessment functions, default profile and H,C list were retained. No fault, group narrowing, request retry, security-setting change or extended client timeout was used. The isolated results filesystem had sufficient space for the unchanged 128 MiB recorder reservation.

The host sent boot keys to enter the installer and one Shift press to wake a blank display during profile preparation. No manual Go probe ran before the automatic first-login command. The account credentials and unattended XML stay private; only hashes and non-secret setup provenance are committed. The prior VM and its captures were retained. Ordinary setup restarts occurred; no pause or forced power-off interrupted this installation/workload.

The native recorder started before imports and the bundle check. Controller startup/imports/checksum work occupied about 62 seconds before the version probe; this preparation interval is separate from the original 30-second version timeout. The check reads the binary, so first executable launch does not imply an untouched file cache. Recorder initialization and the diagnostic Popen observer also distinguish this from a byte-for-byte recreation of the historical controller.

The failure-only capture helper remained armed but was not exercised. Its 15-second limit applies to helper output/exit waiting after a timeout verdict, excluding helper process creation. No late completion would replace a TIMEOUT. Process/thread/image and file coverage is recorded; sampled CPU stacks are not claimed. The historical failure still lacks a contemporaneous trace/dump, and this pass does not prove a fix or rule out an intermittent cause.

Curated records and raw-capture hashes are in [windows-amd64-fresh-replay-02](windows-amd64-fresh-replay-02/). Raw ETL/XML remain private. Read-only host monitoring recorded setup progress/resource samples. The guest shut down automatically after trace finalization.

Verify the saved records and replay the unchanged normal TLS assessments without executing a client or network request:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_fresh_replay.py
```

An optional private collected directory authenticates all raw files and regenerates provider counts and Go lifecycle records from Windows XML. The validator reuses the earlier replay's TLS/raw-trace checks with an explicit data root; their default behavior and original assessor remain unchanged. The earlier acceptance/frozen-model chain is also checked. Verdict logic, schemas, predictions and golden hashes are unchanged. Research paper work remains on hold. Nothing was pushed.
