# Standalone platform checker review

Scope: `tools/platform_checks/check.py`, `LoopbackProbe.java`, and `test_check.py` only. This review covers ordinary IPv4 loopback TCP and inventory collection. No other project sources or artifacts were inspected, and no source changes were made.

## Findings

No blocking correctness issue was identified in the cooperative fixed-payload checks.

- Executables and paths are passed as argument arrays without a shell. Explicit JDK homes support spaces and Windows executable suffixes. Discovery requires both executables in the same resolved directory.
- Both directions compare exact payload bytes and require orderly EOF. Six successful exchanges are required for PASS; discovery, compilation, process failure, and source changes leave the result failed.
- Python listeners and connections use context managers; Java uses try-with-resources. Socket operations, startup polling, and subprocess waits have timeouts. The server subprocess is stopped in a finally block, including termination followed by kill if necessary. Client subprocess timeout handling is supplied by subprocess.run.
- Fresh output directories prevent accidental replacement of previous reports. JSON files are replaced from temporary files in the same directory. This is atomic per file, not a transaction spanning both reports.

## Non-blocking limitations

- Default discovery can encounter macOS Java launcher stubs; the subsequent version/compile checks report failure. An explicit native JDK home is the reliable selection mechanism.
- Socket timeouts apply to individual operations, rather than enforcing a single overall exchange deadline. The fixed cooperative helper keeps this appropriate to the stated scope; this is not a general adversarial network test.
- If output creation or final report writing fails, the CLI raises an exception instead of producing its normal JSON summary. It does not falsely report PASS, but consumers should use the exit status and require both report files.
- The offline Windows path fixture checks naming and argument construction prerequisites; it does not demonstrate execution on Windows. Native Windows execution remains necessary for an actual Windows compatibility claim.

## Validation

`.venv-quality/bin/python -m unittest tools.platform_checks.test_check` passed all **8 tests** after the final portability delta was reviewed. The tests cover path layouts with spaces, mixed JDK rejection, Python framing/EOF, missing JDK reporting and output preservation, subprocess cleanup, early server failure diagnostics, transient readiness-file sharing errors, and JSON temporary-file cleanup.

The final scoped delta retries `PermissionError` while reading the readiness file, retaining the original monotonic deadline and child-exit check. The regression test simulates a sharing error followed by a valid port. The change introduces no new blocking finding; this simulated check does not establish native Windows execution.

Native macOS and Linux runtime results were not independently rerun or inspected in this review; they must be reported separately from this source review. Acceptance of Windows execution remains unverified.
