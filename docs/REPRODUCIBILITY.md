# Reproduce the local testbed

Use Linux with Docker Engine, the Docker Compose plugin, Make and Git. Run as a regular user with access to Docker. No host Python, curl or OpenSSL installation is required for the default targets.

```sh
git clone https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed.git
cd Hybrid-Post-quantum-TLS-Retry-Security-Testbed
make demo
make test
make campaign BOUND=2 REPEATS=1
```

`make demo` builds the image, saves Docker image metadata, runs six bound-1 scenarios with two arms, checks the summary and writes a fresh `artifacts/demo/<run-id>/report.html`. A second invocation preserves the first run. Expected bound-1 results under strict policy are 11 PASS and one deliberately seeded VIOLATION, with zero execution failures, model mismatches and observer disagreements. These are control expectations, not a discovery about default curl retries.

`make test` runs three separate strict suites: core/model, archived legacy, and posthoc analysis. Each rejects failures, errors, skips and empty discovery. `make clean` removes only generated demo/campaign directories, preserving the top-level image metadata and other artifact files. Copy any evidence you want to retain before cleaning.

The first build needs external access to download the pinned Debian base and TLS sources plus distribution build dependencies. Experiment containers run without an external network. Container startup uses a read-only root filesystem, an executable temporary tmpfs, all capabilities dropped, no-new-privileges, and the host user's numeric UID/GID. Generated evidence is the writable bind mount. See [isolation](FIREWALL.md).

## Toolchain and identity

OpenSSL 3.5.5, curl 8.20.0 and Python 3.13.12 sources are pinned by version and SHA-256. Python is compiled against the same OpenSSL headers and libraries. The Debian image is pinned by digest and CI actions by commit. Distribution packages are not locked to a repository snapshot; rebuilding is not guaranteed to produce byte-identical images. The verdict table, rather than timings, ports, UUIDs or certificate bytes, is the reproducibility target.

The build checks Python's loaded SSL version and explicit X25519 group selection, curl's OpenSSL backend and certificate creation. Live suite controls check the actual negotiated hybrid group. Each evidence bundle records tool version output, executable hashes, Python/OpenSSL runtime, source hashes, and Python/_ssl file measurements. `artifacts/container-image.json` supplies the local immutable image configuration ID; repository distribution digests may be empty for a locally built image. The bundle hashes this host-supplied metadata and explicitly labels it unverified attribution, not attestation. Old fixture evidence remains identifiable by its older schema fields.

## Native Windows or Linux

New configured runs preserve their exact host-supplied image metadata in
`container-image.raw.json` within each operation directory, including operations
blocked before sending. Its hash is retained in the evidence manifest. Later Make
invocations can replace the shared inspect file without discarding old snapshots.
The committed sample retains its explicitly identified earlier source format.

Use a Python runtime whose SSL library supports the tested hybrid group, and an OpenSSL-backed curl >=8.13.0. Set `PQC_CURL` and `PQC_OPENSSL` to explicit executable paths, or allow PATH discovery. A Python interpreter with an older SSL backend can fail live controls even when curl supports hybrid TLS. Merely loading a newer SSL library into an interpreter built with older headers is insufficient evidence of API compatibility; use the matched container build or verify the native live controls.

```sh
make RUNNER=native demo
make RUNNER=native test
```

On Windows, pass the intended interpreter explicitly:

```powershell
./pqc_model/run.ps1 -Mode Test -Python 'D:/your-toolchain/python.exe'
```

Replace that example with your installed interpreter. `PQC_PYTHON` selects the PowerShell default. The PowerShell `Test` mode runs the core/model gate only. For the same coverage as `make test`, also run that interpreter with `-B scripts/check_suite.py --legacy` and `-B scripts/check_suite.py --analysis`; both additional gates reject skips and empty discovery.

## Readiness and limits

This is a finite batch runner, not a long-lived Compose service stack. Server construction binds its listener synchronously; relay startup binds before returning; mapping validation checks that workers and routes are live before transfer. Build smoke checks and no-skip live controls provide startup verification without extra readiness connections that would change the measured connection count.

Only synthetic loopback requests are authorized. Conventional RSA authenticates the test server. One curl/OpenSSL integration, shared observer helpers and a six-token depth-1..3 model remain research limits. This phase does not implement additional TLS stacks, HTTP503/capability-change experiments or independent wire analyzers. See [current phase status](PHASE1_STATUS.md).
