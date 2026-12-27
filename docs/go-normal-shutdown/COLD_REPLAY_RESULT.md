# Instrumented ordinary cold-boot replay

The requested bounded reproduction attempt completed on the existing full amd64 Windows guest, with two emulated CPUs. The historical timeout did **not** recur. A successful-run trace was captured; no failing-run trace or timeout dump was produced.

| Observation | Actual result |
| --- | --- |
| Declared valid workload attempts | One version preflight, then twelve ordinary TLS requests |
| Version exit / timeout | 0 / none; original 30-second timeout |
| Version total / process creation / after creation | 4.986122 / 4.717232 / 0.268238 seconds |
| Guest uptime at version start | About 253 seconds; existing installation, not pristine first login |
| Normal TLS application / strict shutdown | 12/12 / 12/12; zero endpoint errors |
| Go processes in trace | 13 starts and 13 exits, all exit code 0 |
| Kernel-Process / Kernel-File events | 16,108 / 65,635 |
| Event loss / buffer loss / circular wrap | 0 / 0 / none |
| Windows tracerpt decode | Exit 0 |

The first preparation failed before any Go command: StartTraceW returned status 112. The original results filesystem had about 126 MiB total and 123 MiB free, below the recorder's 128 MiB reservation. That setup failure remains separately preserved and is not counted as a Go timeout or successful workload attempt. A separate 2 GiB results disk was attached, with the original results retained in prior exports. The valid run recorded 2,142,212,096 free bytes before tracing. No trace limit or client timeout was increased. Preparation and the lost RAM-only pause required additional ordinary boots; only one valid Go workload attempt ran.

The validated native process/file recorder started before importing the existing TLS observation code and before the original bundle integrity check. The harness then used subprocess.run with the original version command and timeout. A diagnostic Popen subclass measured creation in memory; its metadata was written after the version probe. The subclass was removed before normal TLS observations, which used the original observe/assess/summarize functions, default profile and H,C list, without faults, narrowing or request retries. All 52 pinned files remained identical. The separate current localhost certificate from the earlier cohort was reused unchanged.

A failure-only helper was armed to capture process exit/timing information and a normal minidump before subprocess cleanup. Its communicate wait has a 15-second limit after the original TIMEOUT verdict; helper process creation is outside that wait. No late success would replace the failure. This branch was **not exercised or runtime-validated by this successful attempt**. The trace covers process/thread/image and file events; sampled CPU stacks are not claimed. UAC elevation and the instrumented harness are observer effects, so this is not a byte-for-byte recreation of the original first-install environment.

Raw ETL/XML remain private. Collection used a stopped VM export, a raw conversion through UTM's installed QEMU image library, and byte comparison of source guest data against the raw copy. The exported source hash remained unchanged. The raw copy was mounted read-only. Curated records, executed sources, setup failure and capture hashes are in [windows-amd64-cold-replay](windows-amd64-cold-replay/).

Verify saved records and replay the original normal TLS assessments without executing a client or network request:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_cold_replay.py
```

An optional private collected-v2 directory additionally checks every raw hash and regenerates provider counts and Go lifecycle records from the authenticated Windows XML. The verifier follows the prior acceptance/frozen-model chain. The historical timeout's cause remains unknown; this run does not prove a repair. Verdict logic, schemas, predictions and golden hashes are unchanged. The paper remains on hold and nothing was pushed.
