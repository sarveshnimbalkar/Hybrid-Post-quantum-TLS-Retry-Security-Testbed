# Startup and capture hardening result

| Requested issue | Result |
| --- | --- |
| Historical Go startup timeout | Not fixed: it has not recurred in the recorded ordinary cold-boot or fresh-install runs. No causal production-code change is justified. |
| Diagnostic capture mechanism | Fixed exception masking; validated timeout-handler control flow, actual Windows dump creation and collector error reporting. |
| Physical Windows amd64 verification | Requires a real Intel/AMD Windows x64 PC. See [requirements and normal-test command](PHYSICAL_WINDOWS_REQUIREMENTS.md). |

The earlier diagnostic adapter could replace TimeoutExpired with an OSError or other exception from its helper. The new optional `timeout_capture.preserve_timeout` hook always re-raises the original timeout, preserving its deadline, partial output and stderr. Diagnostic exceptions are attached as notes. Unrelated process errors keep their original type. The new private replay revision uses this guard; all archived replay sources remain unchanged.

Six standard-library tests pass. The same tests fail against the legacy handler pattern. These are mocked control-flow tests: no real Go timeout or TLS fault was induced. The guest guard and tested host guard have identical syntax trees. The collector now returns nonzero when a dump cannot be created; its existing JSON fields are retained.

Windows verification first completed twelve ordinary TLS requests, all strict passes with zero endpoint errors. Only after TLS completed, the helper dumped the healthy Python controller process. The dump has an MDMP header, the expected PID, five threads and 49 modules; size 60,680 bytes. The target was alive, and dump API status was successful. A separate invalid-PID API control returned exit 1, recorded an error, and created no dump. This is not a failing Go run. Raw process memory stays private; source bindings, metadata and hashes are in [capture-validation](capture-validation/).

The actual naturally failing Go timeout and its end-to-end dump path remain unobserved. The capture mechanism has been validated, but a healthy-control dump does not prove the historical startup problem is repaired. No startup retry, sleep, deadline extension, fault or group narrowing was applied. Verdict logic, schemas and golden hashes remain unchanged. Research paper work stays on hold, and nothing was pushed.

Run `.venv-quality/bin/python docs/go-normal-shutdown/test_timeout_capture.py` for the six offline control-flow tests. The ordinary TLS observations use the unchanged original assessor, and the earlier frozen-model verifier chain remains applicable.
