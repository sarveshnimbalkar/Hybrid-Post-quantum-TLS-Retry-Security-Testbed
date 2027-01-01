# Hardened collector: three ordinary cold boots

The requested retry used three predeclared cold boots of the existing full amd64 Windows guest, with the hardened collector active. All three completed without the historical startup timeout. Successful-run traces were captured; no naturally failing-run trace or dump was produced.

| Run | Version elapsed | Version exit / timeout | Strict normal TLS | Endpoint errors | Go starts / successful exits |
| --- | --- | --- | --- | --- | --- |
| 03-1 | 6.214332 s | 0 / none | 12/12 | 0 | 13 / 13 |
| 03-2 | 6.457987 s | 0 / none | 12/12 | 0 | 13 / 13 |
| 03-3 | 6.538909 s | 0 / none | 12/12 | 0 | 13 / 13 |

Each boot used one version preflight with the original 30-second timeout, followed by twelve ordinary loopback TLS requests. The stop rule was first startup or TLS failure; all recorded outcomes passed, so all three planned runs completed. All recorder API statuses and Windows tracerpt decodes succeeded, with zero event loss, zero buffer loss and no circular wrap. These are existing-installation cold boots under CPU emulation, not pristine first-login or physical amd64 claims.

The earlier certificate had expired. A fresh two-day localhost fixture was generated once with the existing fixture builder and reused across this batch. Its public certificate and hashes are recorded; private keys remain private. All 52 pinned files, including the original frozen fixture, were left unchanged. Requests used the original default profile, H,C list, endpoint and assessor. No fault, narrowing, request retry, security-setting change or extended timeout was introduced.

The executed timeout guard is byte-identical to the tested committed module. Its six preflight unit tests passed. The collector preserves the original TimeoutExpired if diagnostics fail; a separate capture-error text artifact records exception notes if such an error occurs. No timeout occurred in this batch, so neither that failure-only path nor its Go dump helper ran. Their earlier mocked-handler and healthy-control validation remains separate evidence, not a manufactured Go failure.

Desktop login and standard UAC were handled before each timed command. GUI setup, controller preparation and post-workload trace decoding are not part of the reported version interval. The native process/file recorder starts before the bundle check, which reads the binary. Instrumentation, certificate preparation and use of an existing guest limit equivalence with the original historical first-install failure. No inference that the old problem is fixed follows from these successful runs.

All captures were preserved in separate run directories, collected from stopped guest exports, converted with UTM's installed QEMU image library, byte-compared, and mounted read-only. Curated metadata, executed sources and raw-capture hashes are in [windows-amd64-hardened-replay-03](windows-amd64-hardened-replay-03/). Raw ETL/XML remain private.

Recheck the saved three-run results and the prior frozen-model acceptance chain without executing a client or TLS request:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_hardened_batch.py
```

An optional private collected directory authenticates all raw files and regenerates the decoded Go lifecycle records per run. Verdict logic, schemas, predictions and golden hashes remain unchanged. The historical cause remains unknown. The paper stays on hold and nothing was pushed.
