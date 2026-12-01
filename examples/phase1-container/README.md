# Phase 1 recorded container sample

Source commit: `584dfc03994722415da6ff6b6238b8f9392e50d2`.
[Successful CI run](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/46710719141),
artifact `15521287977`. The same run passed 157 model tests and 21 legacy tests
without skips.

Download this directory and open [report.html](report.html). Its 12 rows cover
six bound-1 scenarios and two control arms: 11 PASS and one deliberately seeded
VIOLATION, with zero execution failures, model mismatches or observer disagreements.
This is not evidence of a discovered curl vulnerability.

Raw `results.json`, `manifest.json`, `summary.json` and per-case evidence/artifact
bytes are preserved from CI. The derived HTML/JSON report was regenerated offline
only to use portable local evidence links. Disposable private keys are excluded;
public test certificates and their original paths remain historical evidence.
No trust root needs to be installed to inspect this sample.

Export verification checked 138 raw artifact hashes, 39 source-file hashes,
the frozen manifest hash, evidence comparison hashes, recorded verdicts and
host-supplied image metadata. See [sample-info.json](sample-info.json) and
[container-image.json](container-image.json). Image attribution is explicitly
unverified host metadata, not attestation. A locally built image may have an
immutable configuration ID without a repository distribution digest.

Reproduce new evidence with `make demo` from the repository root. UUIDs, ports,
certificate bytes and timings will vary; compare verdict tables. Read the
[reproduction guide](../../docs/REPRODUCIBILITY.md) for toolchain and scope limits.
