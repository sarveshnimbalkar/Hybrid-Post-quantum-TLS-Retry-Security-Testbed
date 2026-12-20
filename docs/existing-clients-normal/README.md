# Existing clients: normal native TLS verification

This harness compiles and invokes the unchanged clients/java/Phase3Client.java,
clients/go/main.go and the exact curl argv from pqc_model.clients_v3.curl_command.
It uses only Java/Go `default` and curl `curl-default-retries`, with the existing
initial H,C offer fixed for the whole operation. No failed-first attempt,
retry profile, narrowed offer, group-constrained server, fault proxy, guard,
classifier or study driver is invoked. This is a normal functional check, not
an unconstrained stock-TLS experiment or hybrid/security capability admission.

Three valid synthetic JSON requests per client cover ordinary ASCII, Unicode
with escaped CRLF, and a larger message within the existing Java 4096-byte body
limit. The temporary Python/OpenSSL endpoint always serves a successful HTTP
response to valid normal requests, with ordinary TLS 1.3 shutdown. Each accepted
case requires process success, one client attempt where reported, one observed
TLS connection, one exact HTTP POST/path/body, and TLS 1.3. Go and curl response
bytes are checked; the unchanged Java client checks response status, length and
closure rather than returning response bytes. Original stdout/stderr bytes and
new endpoint observations are retained separately. No existing schemas change.

Both clients and curl retain their original certificate/hostname verification
and custom CA handling. The fixture is a short-lived localhost certificate;
no trust store is modified, and private keys remain in a temporary directory.
No deliberate failure, certificate error, malformed request or duplicate POST
is sent. Unit tests check the harness's own completion decisions using in-memory
records; they are not live negative TLS scenarios.

| Verification | Current recorded status |
| --- | --- |
| Initial laptop Java | 3/3 requests passed with the original client |
| Initial laptop Go | Failed prerequisite: no native Go 1.27+ installed |
| Initial laptop curl | Failed prerequisite: system 8.7.1/LibreSSL cannot run unchanged argv |
| Harness contracts | 7 passed; sample-size regression failed before correction |
| Ruff/format/strict mypy | Passed for the new harness; original model inputs untouched |
| Native Windows/macOS runners | Pending workflow |

The first prototype's largest sample exceeded Java's unchanged input limit;
that input rejection was retained, and the fixture sample was corrected before
acceptance. sample-contract-red.log records the failing regression. No client
was fixed or its limit weakened. Initial missing/unsupported runtime results
remain failed in initial-local-result.json; no client is skipped or substituted.

Requirements follow the existing code: Go 1.27+ (module minimum 1.27.0), a JDK
capable of compiling the Java client (21+), and curl 8.13+/OpenSSL 3.5+ for the
unchanged data/curve flags. Runtime inventories describe selected executables.
JDK selection is explicit --java-home, available native JDK 25/21 runner homes,
then the normal setup selection. Curl selection tries PATH and native
Homebrew/Git/MinGW installations, retaining version probes; an explicit --curl
restricts selection to that executable. Incompatible prerequisites fail rather
than removing flags. Go build uses local toolchains, readonly module metadata
and disabled module downloads. The CI SDK is pinned to Go 1.27.4; it is required
to compile this existing module, not a new application dependency.

Run from the repository root with a supported Python:

```sh
python -m tools.platform_checks.existing_clients --output /absolute/new/results
```

Optional --java-home, --go and --curl select installed native runtimes without
changing global PATH/JAVA_HOME. Use fresh output directories. Socket operations
and client commands have finite waits; compiler waits are longer. Selected local
runtimes and checkout sources are trusted. Missing runtimes, compiler failures,
client failures and source drift produce failure, never fabricated PASS or skip.

This additional normal native check does not replace the strict pinned Docker
suite, change its environment gates, assess fault/retry behavior or establish
universal platform compatibility. Frozen predictions, model verdicts, schemas,
original reports and golden invariants stay unchanged. Paper remains on hold.
