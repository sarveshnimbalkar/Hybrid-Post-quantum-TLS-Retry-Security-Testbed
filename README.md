# Hybrid Post-Quantum TLS Retry Security Testbed

[![Linux reproduction](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/workflows/ci.yml/badge.svg)](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/workflows/ci.yml)

On Linux with Docker Engine, the Compose plugin and Make installed:

```sh
make demo
make test
make campaign BOUND=2 REPEATS=1
make clean
```

The default commands build the pinned TLS image and run with no external network,
a read-only root filesystem and a writable evidence directory. Each demo uses
a fresh subdirectory under `artifacts/demo/`; open its `report.html`.
For an already compatible native toolchain use `make RUNNER=native demo`.

Inspect the [recorded container sample](examples/phase1-container/README.md),
[architecture](docs/ARCHITECTURE.md) and [reproduction guide](docs/REPRODUCIBILITY.md).

New to the project? Read the [simple explanation and quick start](README_SIMPLE.md).

See the [architecture of every phase (0–7)](docs/PHASE_ARCHITECTURES.md) for current
components, data flows and clearly labelled proposed research phases.

For the local Phase 2 controls, test evidence and pending container verification,
read [Phase 2 status](docs/PHASE2_STATUS.md).

For the locally implemented OpenSSL, Go and SunJSSE client configurations and
the measured matrix and preserved mismatch, read [Phase 3 status](docs/PHASE3_STATUS.md).

The [earlier independent audit and repairs](docs/audit-25fa983/README.md) records
three confirmed issues and fresh Windows verification (161 model + 22 legacy tests).

For current Windows/Linux verification and container limitations, read the
[portable runner status](docs/PHASE1_STATUS.md).
The subsequent [Phase 0 recheck](docs/PHASE0_RESOLUTION.md) records the residual
repairs and fresh 148-model-test plus 17-legacy-test results on each platform.

Start with the [working-model README](pqc_model/README.md) for commands, module
guides, security rules and validation records. The local Python implementation
covers P1–P4; experiments use only synthetic payloads and loopback endpoints.

The module guides identify current source responsibilities. Legacy
topic-selection code remains in this checkout; it is not evidence of novelty
or independent research reproduction.

For the local independent observer, mutation checks and completed 1,980-attempt
campaign, read [Phase 4 results](docs/PHASE4_RESULTS.md) and
[remaining gates](docs/PHASE4_STATUS.md). Raw evidence and local preregistration tags are excluded from source publication.

The [Phase 4 bug audit](docs/PHASE4_BUG_AUDIT.md) records three repaired issue
groups, regression evidence and unchanged offline outcomes on the saved campaign.
