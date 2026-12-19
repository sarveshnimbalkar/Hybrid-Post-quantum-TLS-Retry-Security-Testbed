# Normal native TLS interoperability

Standalone Python/OpenSSL and Java/JSSE normal TLS 1.3 exchanges, in both
client/server directions, over IPv4 loopback. No testbed imports, faults,
retries, group overrides, cipher overrides or model verdicts. Default cipher
and named-group selection comes from the selected standard libraries.

The checker uses a freshly generated, short-lived localhost fixture certificate
(RSA 2048/SHA-256) with DNS/IP SANs. Both clients verify the server certificate;
Java enables HTTPS endpoint identification and Python enables hostname checking.
Trust is limited to the temporary fixture. No global trust store is changed.
This is server authentication, not mutual TLS. A random keystore password is
passed through the child environment and is absent from commands and reports.
Temporary keystore/PEM keys and compiled classes are removed on normal completion
or handled failures. A forcibly killed OS process can leave its temporary folder.

Requirements: Python >=3.11 with TLS 1.3 support, and native JDK >=17 containing
java, javac and keytool. No Python or Java third-party dependencies are needed.
Use a fresh output directory; existing results are never overwritten.

Windows PowerShell:

```powershell
python tools/platform_checks/normal_tls.py --java-home "C:\Program Files\Java\jdk-21" --output normal-tls-windows-first
```

macOS:

```sh
python3 tools/platform_checks/normal_tls.py --java-home "/path/to/jdk/Contents/Home" --output normal-tls-macos-first
```

Without --java-home, JAVA_HOME then PATH supply the selected JDK. Output and
temporary directories must be writable. The same source runs on both systems.
Each direction exchanges empty, Unicode/CRLF/NUL/binary, and 4096-byte payloads.
The acceptance check requires exact byte equality, TLS 1.3, matching negotiated
cipher names, successful Java process completion, and unchanged source hashes.
The peers perform normal TLS shutdown. Socket/readiness operations are bounded
at five seconds, subprocess commands at thirty seconds; these are per-operation
limits, not an overall deadline. Runtime/report failures return nonzero and are
recorded as failures, never skipped. Report creation errors can fail loudly
before a complete JSON pair exists. Reports contain no fixture private keys.

| Verification | Result |
| --- | --- |
| Native laptop macOS ARM64 | 6/6 exchanges passed, final source hashes matched |
| Windows AMD64 GitHub runner | 6/6 normal TLS exchanges and 8 helper unit tests passed |
| macOS ARM64 GitHub runner | 6/6 normal TLS exchanges and 8 helper unit tests passed |
| New Python Ruff / format | Passed |
| New Python strict mypy | Passed with --explicit-package-bases |
| Workflow YAML | Parsed; manual-only Windows/macOS matrix verified |
| Original model inputs / golden | All 157 inputs and golden-invariants bytes unchanged |

Local inventory/results are retained alongside this record. The new manual-only
.github/workflows/normal-tls.yml runs only standalone checks and the existing
ordinary-check helper unit tests. It never invokes the model suites. A successful
run verifies the recorded runtimes; it does not certify the entire native model,
its retry/security studies, every JDK or every OS version. No negotiated-group
security claim or performance measurement is made. Research paper remains held.

[Workflow run 50522339495](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50522339495)
passed on source commit `452e0f930a62df0e65c4df9b2762bfe7711f0ce9`. The downloaded reports
under ci-50522339495/ were checked for six passing TLS 1.3 exchanges per platform,
matching peer cipher records and source hashes identical to this checkout. Both
runner jobs also passed all eight unchanged ordinary helper unit tests. Reports
retain their original platform line endings. No new model run was performed.
