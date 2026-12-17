# Independent compatibility protocol review

Reviewed wrapper, study driver, Java contracts, Python tests, and relevant existing runtime/fingerprint helpers by source inspection. No acquisition, network access, or raw evidence inspection performed.

## Findings

- **Medium: annotated tag binds the manifest, not the source tree.** `verify_tag()` verifies only tagged manifest bytes. The recorded fingerprints are compared against working files/classes, but never against source blobs in the tagged commit. A tag can therefore contain a matching manifest and unrelated source files. Before describing the experiment as source-pinned, verify tagged source contents against the manifest (and identify the tagged source commit in integrity output), or explicitly document the weaker manifest/hash commitment. Compiled classes are hashed, which detects subsequent ordinary local drift, but does not establish reproducibility from tagged sources.
- **Medium: validation failures do not gate completion.** `measure()` records `scenario_validation`, but `run()` gates only exceptions and source drift. A fully recorded study with wrong actual cell behavior can return success. Require explicit cell-specific acceptance criteria, including guarded forbidden rejection with no connection and baseline forbidden behavior; preserve failed measurements and distinguish acquisition completeness from protocol validity. This is separate from the known process-error gate work.
- **Low: invalid preflight permanently consumes acquisition directory.** `run()` creates `acquisition` before reading/verifying the manifest and tag. A mistyped tag or stale source prevents retrying the same prepared manifest even though no measurements occurred. Validate first, then atomically create the non-resumable acquisition directory.

## Protocol assessment

The positive cells explicitly authorize both H and C before the operation. The wrapper checks proposal inclusion before delegating, accepts only fixed-offer default/retry profiles, and existing retry logic preserves the proposal. No policy bypass was found within that stated wrapper scope. The negative baseline intentionally violates the original H-only policy and must remain an isolated negative control.

The schedule implements 30 pairs per cell, identical operation data within each pair, adjacent treatment executions, and 15/15 first-treatment balance per cell. The known pending manifest population/task validation remains necessary; current tests exercise schedule generation rather than loaded manifest integrity.

Existing runtime invocation uses `subprocess.run(timeout=30)`, which kills/waits for the direct Java process on timeout. Relay and server cleanup occur in `finally`; cleanup failure is carried in evidence and should participate in the pending completion gate. The wrapper spawns no descendants. Setup exceptions retain a raw failure record; outer rows retain acquisition exceptions, though abrupt termination can leave only started markers. Such interrupted studies should remain incomplete without restarting or selectively replacing failures.

Timing is paired end-to-end process time including JVM startup, wrapper class/config loading and duplicated config parsing. Positive cells can estimate this implementation's invocation overhead under these conditions, not pure allowlist-check latency or general TLS/guard overhead. Forbidden runs measure different work (preflight rejection versus TLS), so should not be pooled into wrapper-cost estimates. Adjacency and balance reduce but do not eliminate cache, load, warmup and temporal confounding.

The tests cover set inclusion, malformed policies, supported profiles, pairing/order and no overwrite, but do not yet prove wrapper subprocess behavior or explicit cell outcome acceptance. No tests were executed during this source-only review.
