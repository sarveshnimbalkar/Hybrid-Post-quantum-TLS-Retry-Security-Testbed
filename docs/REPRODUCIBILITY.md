# Run the testbed

[Documentation](README.md) / Setup

Choose **Docker on Linux** for the pinned toolchain, or **native setup** if you
already have compatible TLS tools. Commands below run from the repository root.

## Linux with Docker

Install Git, Make, Docker Engine, and the Docker Compose plugin. Your account
must be able to run Docker.

```sh
git clone https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed.git
cd Hybrid-Post-quantum-TLS-Retry-Security-Testbed
make demo
```

The first build downloads the pinned dependencies. Experiment containers use
loopback with no external network. Each demo preserves a new directory at
`artifacts/demo/<run-id>/`; open its `report.html`.

| Command | Scope |
| --- | --- |
| `make demo` | Six v1 cases × two arms: a small curl campaign plus its acceptance check |
| `make test` | Core/model, archived legacy, and posthoc analysis suites |
| `make campaign BOUND=2 REPEATS=1` | Larger bounded v1 curl campaign plus acceptance check |
| `make demo-v2` | Selected v2 model-extension smoke campaign |
| `make clean` | Remove named generated demo/campaign directories; preserve evidence you need first |

These commands do not run the complete Go/Java repeat study.

## Native setup

You need:

- A Python runtime built with compatible SSL headers and libraries supporting
  the tested hybrid group, `X25519MLKEM768`.
- OpenSSL and an **OpenSSL-backed curl 8.13.0 or newer** with the required groups.
  A system curl using another TLS backend is not interchangeable.
- Scapy **2.6.1** for the offline observer tests. It is already included in the
  Docker image. Native installations can use the hash-pinned requirement below.

Finding an executable or printing a version does not establish TLS capability.
Live controls in the strict suite check the actual behavior.

### Windows

Select your installed tools once per PowerShell session. **Replace these example
paths** with your real executable paths:

```powershell
$env:PQC_PYTHON = 'D:/tls-toolchain/python.exe'
$env:PQC_CURL = 'D:/tls-toolchain/curl.exe'
$env:PQC_OPENSSL = 'D:/tls-toolchain/openssl.exe'
```

If the pinned observer dependency is absent and your selected Python has pip:

```powershell
& $env:PQC_PYTHON -m pip install --require-hashes --only-binary=:all: -r requirements-phase4.txt --target artifacts/python-v4
```

Then use **one command**:

```powershell
./scripts/run_all.ps1
```

It runs the three strict suites, creates a fresh bound-1 curl campaign, checks
the summary, and opens the HTML report. It stops on a failed stage and restores
the caller's tool environment. It installs nothing automatically.

| Option | Example |
| --- | --- |
| Keep the browser closed | `./scripts/run_all.ps1 -NoOpen` |
| Select an interpreter explicitly | `./scripts/run_all.ps1 -Python 'D:/tls-toolchain/python.exe'` |
| Select TLS binaries explicitly | `-Curl 'D:/tls-toolchain/curl.exe' -OpenSSL 'D:/tls-toolchain/openssl.exe'` |
| Increase the bounded campaign | `./scripts/run_all.ps1 -Bound 2 -Repeats 3` |

Without `-Python` or `PQC_PYTHON`, the runner searches PATH. Ensure the selected
interpreter is the TLS-capable one. The older `pqc_model/run.ps1 -Mode Test`
command runs only the core/model gate, rather than all three suites.

### Linux without Docker

Select the compatible tools on PATH or set `PQC_CURL` and `PQC_OPENSSL` before
starting Python. Use the same observer pin for the complete suite.

```sh
make RUNNER=native demo
make RUNNER=native test
```

If necessary, select the interpreter with `PYTHON=/path/to/python3`.

## Read the output

| Output | Meaning |
| --- | --- |
| `report.html` | Human-readable comparison with local evidence links |
| `summary.json` | Campaign counts, failures, mismatches, and disagreements |
| `manifest.json` | Inputs and predictions frozen before execution |
| `results.json` | Per-case outcomes |
| Per-operation directories | Client, wire, server, and provenance records |

The Windows all-in-one runner writes under `artifacts/all-in-one/<run-id>/`,
including a console transcript and `campaign/` directory. Direct evaluator
commands default to fresh `pqc_model/runs/` directories. Keep the whole output
directory; the HTML alone is not the experiment record.

For the small strict bound-1 demo, the expected control table is **11 PASS and
one deliberately seeded VIOLATION**, with zero execution failures, model
mismatches, and observer disagreements. A PASS does not imply completion.
These expectations do not describe the larger Go/Java study.

The strict test gates reject failures, errors, skips, and empty discovery.
Campaign acceptance checks require completed status, a positive row count, and
zero summary failures/mismatches/disagreements for v1. They trust producer fields;
inspect retained evidence before making stronger claims.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Tool unavailable | Set explicit executable paths and confirm the files exist |
| TLS/group or Python SSL failure | Verify the matched Python/OpenSSL build; an ordinary interpreter may lack the required APIs |
| curl backend rejected | Use OpenSSL-backed curl; inspect `curl --version` |
| Missing observer dependency | Install the pinned requirement into the native environment or `artifacts/python-v4` |
| Existing output directory rejected | Choose a new directory; previous evidence is intentionally preserved |
| Campaign rejected | Read mismatch/failure fields and per-row evidence; do not change predictions simply to obtain acceptance |
| Tests say OK but exit is nonzero | Check for skips; strict gates reject skipped controls |
| PowerShell blocks a script | Follow your organization's script-signing policy or invoke the documented Python entry points |

Individual native gates are:

```sh
python -B scripts/check_suite.py
python -B scripts/check_suite.py --legacy
python -B scripts/check_suite.py --analysis
```

Use your selected TLS-capable interpreter in place of `python`.
`python -m pqc_model.evaluate_v1 --help` lists campaign options.

## Toolchain and containment details

The Dockerfile pins OpenSSL **3.5.5**, curl **8.20.0**, Python **3.13.12**, source
SHA-256 values, and the Debian image digest. Distribution build packages are not
locked to a repository snapshot: byte-identical rebuilds are not promised.
Versions are tested pins, not claims about the latest releases.

Experiment containers have a read-only root filesystem, an executable temporary
tmpfs, dropped capabilities, no-new-privileges, and a writable evidence mount.
See [isolation](FIREWALL.md) for exact boundaries.

Runtime evidence retains executable/source hashes, Python/SSL measurements, and
available per-run image metadata. Host-supplied image identity is explicitly
unverified attribution, not attestation. New runs preserve their own
`container-image.raw.json` snapshots rather than relying on a shared mutable file.

The [recorded container example](../examples/phase1-container/README.md) identifies
an earlier validated sample. Later source edits and complete Phase 4 container
verification need their own evidence. The fixtures bind only loopback, use
synthetic payloads and disposable RSA test certificates, and do not install OS
trust. Read the [limitations](../limitations.md) before reusing conclusions.
