# Native process/file recorder validation

The earlier captured first launch spent 4.553489 seconds before its ETW process-start notification, 0.187871 seconds in the recorded process lifetime, and 0.013865 seconds after its process-exit event. Later launches spent about 0.007 seconds before process-start and about 0.12 seconds in the process lifetime. These are observations from the later-login capture, not an explanation of the historical 30-second timeout.

A native Windows ETW controller was validated to reduce instrumentation startup work. It calls StartTraceW/EnableTraceEx2 directly, avoiding a recorder executable before the target process. The controller uses bounded circular storage and stops its owned session in cleanup. It records process/thread/image and file events; it does not provide sampled CPU stacks or claim full GeneralProfile coverage.

| Validation | Actual result |
| --- | --- |
| Recorder start and provider enable | 0.012419 seconds total; all API statuses 0 |
| Kernel-File / Kernel-Process events | 823 / 53 |
| Known file marker / command-image events | 4 / 17 |
| Event or buffer loss / circular wrap | 0 / none |
| Normal child command | Exit 0; 0.153598 seconds |
| Go launches / TLS requests | 0 / 0 |

The existing two-vCPU amd64 Windows guest was used for this recorder validation. Source hashes bind the executed controller to the saved source. Raw ETL/XML remain private; curated records and raw-capture hashes are in native-etw-validation/. Recheck with `.venv-quality/bin/python docs/go-normal-shutdown/check_native_etw_validation.py`.

A separate fresh installation was prepared to use this validated recorder at first login, with the pinned Go version command and its original 30-second timeout. Its first provisioning attempt stalled while creating the Windows setup-platform object, before image application or any Go launch. Private setup logs were preserved, and a same-configuration installer recovery was started. Fresh first-login Go capture remains pending until actual records establish completion.

No production behavior, verdict, schema, prediction or golden hash changed. This is ordinary runtime diagnosis, with no fault injection or group narrowing. The original timeout remains unresolved. Research paper work is on hold and nothing was pushed.

Subsequent local recovery completed the pending fresh installation and first-login capture: three ordinary Go launches passed, and the process/file trace had zero loss. See [the first-login result](FIRST_LOGIN_RESULT.md). The earlier provisioning failure and original timeout records remain unchanged.
