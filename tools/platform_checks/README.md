# Ordinary Java/Python platform checks

This standalone utility inventories the selected Python/JDK and checks ordinary
IPv4 loopback TCP. It has no imports from the testbed, uses its own cooperative
Java echo helper, and does not change model clients, settings, or frozen data.

| Requirement | Windows | macOS |
| --- | --- | --- |
| Python | 3.11 or newer | 3.11 or newer |
| Java | Native JDK 8 or newer, including `javac` | Native JDK 8 or newer, including `javac` |
| Permissions | Ordinary user; writable output/temp directories | Ordinary user; writable output/temp directories |
| Network used by checker | IPv4 loopback only | IPv4 loopback only |

Run from the repository root. Pick an output directory that does not already
exist; the checker refuses to overwrite prior results.

Windows PowerShell:

```powershell
python .\tools\platform_checks\check.py --java-home "C:\Program Files\Java\jdk-21" --output ".\artifacts\platform-checks\windows-first"
```

macOS:

```sh
python3 tools/platform_checks/check.py --java-home "/path/to/jdk/Contents/Home" --output "artifacts/platform-checks/macos-first"
```

The Python script and Java source are identical on both systems. Supply the
actual JDK home; Windows uses `bin/java.exe` and `bin/javac.exe`, macOS uses
`bin/java` and `bin/javac`. Without `--java-home`, the checker uses `JAVA_HOME`,
then PATH. macOS `/usr/bin/java` can be a launcher stub without an installed JDK;
such a failure is recorded and never counted as a passing Java check.

| Check | Expected observation |
| --- | --- |
| Java client → Python server | Exact request/response bytes, cooperative output shutdown and EOF |
| Python client → Java server | Same exchange with server/client roles reversed |
| Payloads in each direction | Empty, UTF-8/CRLF/NUL/non-UTF-8 bytes, and 4,096 binary bytes |
| JVM processes | Exit zero and emit the exact expected completion marker |
| Source binding | Helper and checker SHA-256 values match before and after execution |

The Java helper is compiled locally in a temporary directory. Timeouts apply to
individual socket operations, readiness, compiler/client processes and cleanup;
this is not an overall performance benchmark or a hostile-process sandbox.
Transient Windows ready-file sharing errors are retried within the same
readiness deadline. Child processes, streams, sockets and temporary files are
closed after normal execution or an ordinary failure.

`inventory.json` records Python, OS, selected JDK version commands, compilation
and diagnostic source fingerprints. `result.json` records all six exchanges,
errors and the overall result. Reports use temporary files followed by replace.
The selected JDK launcher identity/version is not a complete loaded-library
attestation. Output-folder/report-write errors fail loudly, potentially before
a complete report can be saved. Missing or failed Java checks return a nonzero
exit status; they are not skipped or converted to PASS.

Unit contracts from the repository root:

```sh
python -m unittest tools.platform_checks.test_check
```

Native Windows AMD64 and macOS ARM64 execution passed in the manual workflow;
see the acceptance record for versions and downloaded reports. An ordinary
Windows interoperability run does not require the lost original
Windows installation, historical registry, private keys, or old study outputs.
See the linked acceptance record for what was actually executed on this laptop.

[Acceptance record](../../docs/platform-checks/README.md)

A manual-only GitHub Actions workflow,
[ordinary-platform.yml](../../.github/workflows/ordinary-platform.yml), runs the
same checker and unit tests on Windows and macOS runners. It uses each runner's
JDK selected through `JAVA_HOME` and records the actual version; it does not
install or change the model toolchains. A future workflow run is separate from
this laptop's acceptance results.
