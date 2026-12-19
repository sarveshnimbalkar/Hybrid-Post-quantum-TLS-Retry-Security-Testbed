# Ordinary platform checks — acceptance record

This is a standalone plaintext IPv4 loopback utility. It has no model imports,
TLS operations, group selection, fault injection, or evidence reinterpretation.
The research paper remains on hold.

| Validation | Observed result |
| --- | --- |
| Native macOS unit contracts | 8 passed |
| Linux unit contracts | 8 passed |
| Linux Java/Python exchanges | 6/6 passed, both directions |
| Native macOS Java/Python exchanges | 6/6 passed natively on this laptop |
| Native Windows execution | Not run; a Windows machine or manual CI run is required |
| Missing-runtime control | Exit 2, failed result, zero exchanges; no skip/PASS |
| Ruff / formatting / strict mypy | Passed for the standalone Python utility |
| Manual workflow syntax | YAML parsed; manual trigger and Windows/macOS matrix verified |
| Independent source review | No blocking findings; see independent-review.md |
| Existing model input hashes | All 157 match the established audit manifest |
| Golden invariants | Byte-identical; see model-integrity.json |

The full model suite was not rerun for this isolated addition. Its previous
405-test result is historical; the new ordinary checks do not establish a new
model verdict or reproduce the lost Windows installation.

The same Python and Java sources support Windows `.exe` paths, macOS native
paths, JDK homes containing spaces, finite socket/process waits and atomic
per-file report writes. A simulated Windows ready-file sharing error is covered
by a regression test; this does not replace native Windows execution.

Runtime reports bind the checker/helper hashes before and after each run.
`source-manifest.json` binds the reviewed source and unit tests. Linux reports
are linux-inventory.json and linux-result.json. Unit, lint and typing logs are
kept alongside this record. JDK/compiler versions are recorded in inventory,
rather than inferred from executable names.

[Usage and Windows/macOS commands](../../tools/platform_checks/README.md).
The manual-only workflow is prepared locally; it has not been pushed or run.
It records the runner's selected JDK and uses an isolated Python version without
installing model dependencies. A Windows PASS remains pending until its six
checks actually run successfully.

No historical Windows project folder, registry file, private key or original
installation is needed for these ordinary checks. The lost device prevents
confirmation of its historical environment and failure cause.

Native Mac validation used an isolated, publisher-checksum-verified Eclipse
Temurin JDK 21.0.13.1+2. The archive source and SHA-256 are recorded in
native-jdk-provenance.json. [Official release](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2).
The JDK lives outside the repository and is not included in the portable ZIP.
macos-inventory.json records the native runtime and successful compilation;
macos-result.json contains all six successful exchanges. No global Java setting
was changed.
