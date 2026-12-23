# Repaired Go client: local Windows acceptance

| Platform / execution | Normal HTTP | Strict TLS shutdown | Endpoint errors |
|---|---:|---:|---:|
| Windows 11 IoT Enterprise LTSC 2024 evaluation, ARM64 kernel; native ARM64 Go | 12/12 | 12/12 | 0 |
| Same Windows ARM64 OS; amd64 Go through Windows x64 compatibility | 12/12 | 12/12 | 0 |
| Earlier final-source native macOS ARM64 run | 12/12 | 12/12 | 0 |

The repaired executables match the Windows build hashes recorded for cleanup commit `5214d4bf`. Native Windows used Python 3.14.11 ARM64 and OpenSSL 3.5.10, on kernel 10.0.26100 (24H2). The registry's ProductName string reports Windows 10 IoT Enterprise LTSC 2024 Evaluation; platform and installer identify Windows 11. Raw values are retained without relabeling.

Each Windows binary received one predeclared population of twelve normal requests, three original body samples repeated four times. Every operation used default profile, unchanged H,C group list, one attempt and one connection. The original endpoint and assessments were copied byte-for-byte; no debugger, fault injection, group narrowing, request retries, ignored shutdown errors, or changed timeout/acceptance rule was used. Both populations completed before guest shutdown. This is native Windows-kernel testing, not Wine or a cross-compile result. The amd64 executable ran in compatibility mode; this does not establish execution on a native amd64 kernel or reproduce the original hosted Windows environment exactly.

One bootstrap failure preceded all requests: the pinned Python embeddable package omits venv, imported by an existing helper. That zero-request failure is retained in `windows-native-evaluation/setup-attempt-01/`. Genuine venv sources from the same CPython v3.14.11 release were added; no module was stubbed and no original source was patched. The completed cohort was not rerun to obtain a pass.

A separate UTM 5.0.9 VM was created with four CPUs, 6 GiB RAM, a new 64 GiB disk, TPM/UEFI and no network interfaces or personal folder shares. Its offline evaluation installation displayed an unactivated/license-expired notice; licensing controls and the clock were not altered or rearmed. No license was purchased. The existing Ubuntu VM was not modified. The Windows guest is stopped. Private fixture keys, generated VM credentials, OS media and VM disk images remain outside Git; only observations, hashes and the exact controller text are retained here.

The bundle source and executable hashes were checked inside Windows before and after execution. Saved controller source hashes match the executed controller. The strict record verifier checks both cohorts, one-attempt/one-connection invariants, current source bindings and original 157 input/golden hashes. Reproduce offline with `.venv-quality/bin/python docs/go-normal-shutdown/check_windows_native.py`; this launches no requests.

The original Windows failures, including the earlier 8/12 exit-snapshot result, remain unchanged. These finite passes validate the repaired normal client in the stated configurations; they do not retroactively change published results or prove all Windows versions behave identically. Verdict logic, schemas, predictions and golden data remain frozen. No code was pushed and no remote workflow was launched. Research paper work remains on hold.
