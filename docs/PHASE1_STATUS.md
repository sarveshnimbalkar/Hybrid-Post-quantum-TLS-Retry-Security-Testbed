# Phase 1: reproducible isolated research runner

The runner and evidence bundle are implemented. The recorded matched-toolchain
container run below passed the full suites and demo. The CI badge links the latest
push status; it does not replace the source-specific records in this document.

## Recorded successful execution

[CI run 46710719141](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/46710719141)
ran source `584dfc03994722415da6ff6b6238b8f9392e50d2` on a fresh GitHub Linux runner:

| Check | Recorded result | Evidence |
| --- | --- | --- |
| Container model suite | 157 passed, zero skips, 23.400 seconds | [test log](phase1-verification/container-tests.txt) |
| Container legacy suite | 21 passed, zero skips, 0.503 seconds | [same test log](phase1-verification/container-tests.txt) |
| Container bound-1 demo | 12 rows: 11 PASS and one expected seeded VIOLATION | [demo log](phase1-verification/container-demo.txt) |
| Demo agreement | Zero execution failures, model mismatches or observer disagreements; strict gate accepted | [sample summary](../examples/phase1-container/summary.json) |
| Sample export | 138 raw artifact hashes and 39 source hashes verified; raw evidence preserved | [sample information](../examples/phase1-container/sample-info.json) |
| Windows model suite | 157 passed, zero skips, 95.779 seconds | [test log](phase1-verification/windows-tests.log) |
| Windows legacy suite | 21 passed, zero skips, 4.404 seconds | [legacy log](phase1-verification/windows-legacy.log) |

Test durations are not expected to reproduce. The model count grew from 148 by seven provenance
tests, one report relocation test and one strict legacy CLI test. The legacy count
grew from 17 by four portability/Sandbox-generation tests.

## Reproduce and inspect

```sh
make demo
make test
make campaign BOUND=2 REPEATS=1
make clean
```

Default Make commands require Linux, Docker Engine, Compose and Make. They build
the image, record its identity and run with no external network, a read-only root,
restricted capabilities and a writable evidence mount. `RUNNER=native` selects an
already compatible native toolchain. Demo/campaign UUID directories preserve older
runs. Both test scopes reject skips. See [instructions](REPRODUCIBILITY.md),
[architecture](ARCHITECTURE.md), [isolation](FIREWALL.md) and the
[inspectable sample](../examples/phase1-container/README.md).

The CI workflow exercises the public `make test` and `make demo` commands, runs the
demo twice, and compares their safety/completion/delivery verdict tables. Refer to
[the workflow](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/workflows/ci.yml)
for the execution status of the latest commit. The sample above comes from the
identified earlier successful run, rather than silently substituting newer data.

## Repairs and provenance

- Core and legacy tool selection no longer embeds an operator's host installation
  paths. The optional Sandbox generator requires explicit source/tools mappings.
  Historical logs and synthetic foreign-path fixtures retain their original bytes.
- Debian base image and CI actions are pinned by digest/commit. Python 3.13.12,
  OpenSSL 3.5.5 and curl 8.20.0 source archives are pinned by version and SHA-256.
  Python is compiled against the same OpenSSL headers and libraries.
- Build checks cover SSL version, explicit X25519 selection, curl's backend and
  certificate generation. Live controls verify hybrid and classical paths.
- Evidence records tool versions/backend output, binary/source hashes, Python/_ssl
  measurements and host-supplied image identity with a metadata hash. This is
  explicitly unverified attribution, not attestation. Reports use portable links.

Original failed runs remain available: [135 tests, one failure/18 errors](phase1-verification/initial-container-tests.txt)
and [157 tests, two errors](phase1-verification/revised-container-tests.txt).
The first repair installs OpenSSL configuration, checks certificate creation and
makes temporary executable tests supported. The second builds the interpreter
against the matched TLS toolchain after X25519 selection failed in distro Python.
No tests were removed or disabled to obtain the successful run.

## Review and limits

Independent bounded reviews cover [container configuration](PHASE1_CONTAINER_REVIEW.md),
[portable paths](PHASE1_PATHS_REVIEW.md) and [provenance](PHASE1_PROVENANCE_REVIEW.md).
A final runtime reviewer passed 22 focused tests plus four portability controls;
no substantiated defect was found in that scope. Documentation review completed
after one usage-limit interruption and requested the matched-Python clarification.
These reviews are not a converged EGM loop or exhaustive bug detection.

Distribution packages and the GitHub host image are not fully locked. Rebuilding
is not a byte-identical-image guarantee. The sample is one Linux/Docker environment;
verdicts, not UUIDs/ports/certificates/timings, are the reproduction target. Optional
Windows Sandbox execution remains unverified. Docker is absent locally and the
Kali VM was powered off during this phase; its older native results remain in the
[baseline records](BASELINE.md).

This is a synthetic loopback research harness using one curl/OpenSSL stack,
conventional RSA authentication, shared observer helpers and a bounded six-token
model. Independent stacks/analyzers, HTTP503/capability-change extensions, N=30
research campaigns, prior-art replication and novelty gates belong to later phases.
No public-service production readiness or zero-defect claim is made.

Planning self-assessment, not an independent rating: engineering 8/10 (tested
runner and preserved evidence); rigor 4/10 (independent measurement still missing);
reproducibility 8/10 (pinned sources, CI and inspectable sample, mutable package
closure); research value 3/10 (current arms are controls). Paper, innovation and
impact remain conditional on the later experimental and human full-text gates.
