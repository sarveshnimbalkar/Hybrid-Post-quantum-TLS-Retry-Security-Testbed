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

| Verification | Final recorded status |
| --- | --- |
| This laptop, native macOS ARM64 | Existing Java 3/3, Go 3/3, curl 3/3 passed |
| Hosted Windows AMD64 | Existing Java 3/3, Go 3/3, curl 3/3 passed |
| Hosted macOS ARM64 | Existing Java 3/3, Go 3/3, curl 3/3 passed |
| Harness contracts | 8 passed locally and on each hosted platform |
| Ruff/format/strict mypy | Passed for the new verification/build tools |
| Original source and golden invariants | Unchanged; original 157 model-input hashes match |
| Earlier Windows Go shutdown reset | Retained as an open observation; no original client repair applied |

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

Initial workflow 50607846660 is retained under initial-ci-50607846660/. A Windows
Go request completed with HTTP 200, expected response bytes and one client
connection, but the endpoint's TLS shutdown raised WinError 10054. This is a
strict endpoint-check failure, not evidence of a cryptographic weakness or a
diagnosis of the lost historical Java environment. Its cause is not established.
The harness now preserves the received HTTP data when teardown fails; the same
error still fails acceptance, as pinned by a unit regression. No client behavior
or acceptance error gate was changed.

Windows stock curl used Schannel. The next workflow builds native MSVC curl
8.20.0/OpenSSL 3.5.5 from the unchanged Dockerfile's upstream source SHA256 pins,
using native Win32 Perl and CMake. It installs only below runner.temp, leaves
global settings alone, and supplies that explicit executable through the
PQC_NORMAL_CURL/--curl selection. HTTP/client deadlines and all original argv
flags remain unchanged. The longer CI job limit allows compilation only.
The strict pinned Docker test suite is still separate and unmodified.

This laptop's missing native runtimes were installed in a user cache without
changing PATH or trust stores: Go 1.27.4 from the official checksum-pinned Darwin
archive and source-built curl/OpenSSL using those same upstream pins. The actual
unchanged Java, Go and curl programs each passed all three normal requests.
Full local acceptance records will be retained with the final verification.

## Final native verification

[Workflow 50609025050](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50609025050)
passed on source commit `614de552`. Full downloaded normal-client output,
endpoint observations and inventories are retained under ci-50609025050/;
local-macos-final/ contains this laptop's nine successful exchanges. The
Windows native build receipt binds its binary hash and upstream source pins.
Current source-manifest.json matches the tested commit and this checkout.

| Configuration | Java | Go | curl / TLS backend |
| --- | --- | --- | --- |
| Laptop macOS ARM64 | 21.0.13.1 | 1.27.4 | 8.20.0 / OpenSSL 3.5.5 |
| Hosted Windows AMD64 | 25.0.5.1 | 1.27.4 | 8.20.0 / OpenSSL 3.5.5, native MSVC build |
| Hosted macOS ARM64 | 21.0.13.1 | 1.27.4 | 8.24.0 / OpenSSL 4.1.1 |

All final cases retained process exit zero, one observed connection/request,
TLS 1.3, exact request bytes and successful shutdown. Original configured H,C
offers and only the default/no-added-retry profiles were verified in every argv.
No group negotiation/security-admission conclusion is inferred from these
functional outcomes. Java's response-body limitation remains as stated above.

The earlier Windows Go HTTP-complete/shutdown-reset case did not recur in the
final verification. It is retained as an unresolved observation, not declared
fixed: the Go source was unchanged, and one successful subsequent run cannot
establish its cause, a flake rate or universally clean shutdown behavior. No
retries were used to turn that earlier failed operation into a passing one;
the final verification used fresh, separately recorded normal operations after
the missing curl prerequisite and diagnostic data retention were addressed.

Only these normal-path configurations/cases were verified. The complete native
model, alternate client profiles and the historical Windows installation are
not certified by this result. The original strict Docker suites were not rerun
or weakened. All original verdicts/predictions/schemas and golden values remain
untouched, and the research paper stays on hold.

## Subsequent normal Go shutdown finding

The [phase-traced normal investigation](../go-normal-shutdown/README.md) later
reproduced Windows shutdown errors: all 12 HTTP exchanges completed, while
5 reset and 1 abort occurred in endpoint TLS shutdown. macOS completed 12/12
cleanly. The earlier successful verification above remains a historical bounded
run, not a guarantee of clean shutdown. The exact causal mechanism remains
unconfirmed; source behavior, strict checks and golden values were not changed.
