# Phase 4 posthoc analysis

The current implementation includes the separately reviewed 2026-12-07 input
hardening revision. Its classifier version and source hashes distinguish it from
the preserved original analysis. See the [bug audit](../../docs/PHASE4_BUG_AUDIT.md).
Malformed labels are excluded from comparison denominators, invalid latency
samples are counted as missing, and non-string/non-null cell identifiers are
explicitly rejected. Raw original input is never overwritten.

This separate offline analysis was prepared on 2026-12-06 after the feasibility
pilot was known, and applied to the completed N=30 campaign on 2026-12-07.
It is **posthoc**, not a replacement for preregistered results. Acquisition code,
original predictions and recorded outputs remain unchanged.

`eligible_unlinked.py` implements the bounded alternative described in
[methodology and limitations](../../docs/PHASE4_METHOD_LIMITS.md).
It excludes consistently failed, finalized zero-receipt handshakes from the
eligible group set. It retains connection identity and handshake evidence for
integrity checks, while withholding receipt attribution from policy inference.
It does not prove that linkage is universally necessary or unnecessary.

`analyze_completed.py` consumes saved extraction and fixture evidence; it does
not rerun acquisition or independently authenticate that evidence. Input hashes,
original rows, missing observations, errors and actual denominators are retained.
The project assessor is a comparison reference, not independent ground truth.
Results are reported for all attempts and the original scenario-valid subset.
Elapsed times include client invocation/startup and are descriptive, not isolated
network latency or causal guard overhead.

From the repository root:

```powershell
python -B -m unittest discover -s analysis/phase4 -p 'test_*.py'
python -B analysis/phase4/analyze_completed.py --completed-campaign --results artifacts/phase4-n30/results.json --output artifacts/phase4-posthoc/new-analysis
```

Use only a completed input campaign and a new output directory. The completion
flag is an operator assertion; the runner refuses to overwrite an existing output.
The raw campaign remains under ignored `artifacts/`, including disposable setup
keys that must not be published. See [measured results](../../docs/PHASE4_RESULTS.md)
for retained findings and their boundaries. Fifteen focused offline tests passed
after copying these exact analysis sources into this directory.

`verify_completed.py` preserves the exact completed-campaign verification tool
used locally. It checks the fixed 1,980-row population, all saved evidence
bindings, source/runtime/dependency hashes, local tag and summary recomputation.
It imports the acquisition validator but launches no clients or measurements.
Run from the repository root with the frozen toolchain and retained raw evidence:

```powershell
$env:PQC_CURL='C:/msys64/usr/bin/curl.exe'
$env:PQC_OPENSSL='C:/msys64/mingw64/bin/openssl.exe'
python -B analysis/phase4/verify_completed.py
```

Use the actual compatible Python interpreter (the recorded run used
`C:/msys64/mingw64/bin/python.exe`). This verifies that local frozen snapshot;
it does not promise that machine-specific runtime pins exist on another host.
Current repaired acquisition source intentionally differs from the preregistered
tag: use the recorded source snapshot for original pin verification. Do not edit
the frozen manifest to make a newer tree pass its source check.
The initial development check compared integer outcome keys with JSON string
keys; the preserved tool normalizes through JSON before comparing summaries.
