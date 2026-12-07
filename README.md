# Hybrid Post-Quantum TLS Retry Security Testbed

A research tool for checking whether retries preserve an operation's original TLS
key-exchange policy. It separates **safety**, **delivery** and **completion**, and
retains disagreements between predictions and measured behavior.

It uses synthetic markers, disposable test certificates and loopback services.
Deliberately narrowing retry wrappers are positive controls, not discoveries of
vulnerabilities in client defaults. Read the [limitations](limitations.md) before
using results in a paper or comparing tools.

## One-command demonstration

On Linux with Docker Engine, the Compose plugin and Make installed:

```sh
make demo
```

This builds the pinned toolchain and runs a small curl-based demonstration in a
container with no external network, a read-only root filesystem and writable
local evidence. Each invocation preserves a fresh directory under
`artifacts/demo/`; open its `report.html`. Building the image requires downloads;
the experiment itself uses loopback. See [reproduction](docs/REPRODUCIBILITY.md)
and the [recorded container sample](examples/phase1-container/README.md).

```sh
make test                         # core, archived legacy and posthoc strict suites
make campaign BOUND=2 REPEATS=1    # bounded v1 campaign, not the full client matrix
make clean                        # removes only named generated demo/campaign outputs
```

With an already compatible native TLS toolchain, use `make RUNNER=native demo`.
The native Python interpreter must actually support the required TLS features;
installing quality tools does not establish hybrid TLS capability.

## Architecture

```mermaid
flowchart LR
    spec["Bounded scenario + original operation policy"] --> predictions["Frozen predictions / tagged repeat plan"]
    spec --> client["Selected curl, Go or SunJSSE configuration"]
    client --> relay["Loopback fault relay"]
    relay --> server["Local TLS server + plaintext-read capture"]
    client --> records["Invocation, wire and server records"]
    relay --> records
    server --> records
    records --> assess["Evidence validation + safety / delivery / completion"]
    records --> observer["Independent Scapy parsing + finite baselines"]
    predictions --> report["Comparison, variability, mismatches and limits"]
    assess --> report
    observer --> report
```

The default demo exercises the curl path. The separate real-client campaign
measured eleven named configurations across OpenSSL-backed curl, Go and SunJSSE;
it is not an unconstrained test of every library default. See the
[system architecture](docs/ARCHITECTURE.md),
[architecture of every phase](docs/PHASE_ARCHITECTURES.md) and
[simple explanation](README_SIMPLE.md).

## Research questions and evidence

| Question | Experiment / implementation | What is currently supported |
| --- | --- | --- |
| RQ1: Which selected clients preserve policy after failure? | Six-case, eleven-configuration v3 matrix | [Measured client results](docs/PHASE3_RESULTS.md); narrowing wrappers remain controls |
| RQ2: What evidence supports a delivery-policy verdict? | Independent parsing, linked/unlinked baselines and field ablations | [Phase 4 results](docs/PHASE4_RESULTS.md); globally minimal evidence and universal linkage necessity are not established |
| RQ3: What do policy-preserving controls prevent, and at what cost? | Guarded configurations, completion and invocation durations | Observed control behavior; compatibility false blocks and causal guard overhead remain unmeasured |
| RQ4: Where does the model disagree with execution? | Frozen predictions versus retained observations | [Mismatch diagnostics](docs/PHASE4_DIAGNOSTICS.md), including invalid scenarios and unknown causes |

The Phase 4 local repeat recorded 1,980 attempts, including 11 invalid fault
scenarios, 120 reference inconclusives and 169 model-mismatch rows. These counts
are preserved historical results, not promises for a rerun. Posthoc analyses are
labelled separately. [The subsequent audit](docs/PHASE4_BUG_AUDIT.md) fixed parser
and input-validation issues without changing outcomes in offline reassessment.
Full raw evidence and local preregistration tags were not published.

## Repository map

- [`pqc_model/`](pqc_model/README.md): active model, policy, clients, loopback
  fixtures, observers, assessors and regression tests; the active wire relay is
  `pqc_model/wire.py`.
- [`clients/`](clients/README.md): real Go and Java client configurations.
- [`analysis/phase4/`](analysis/phase4/README.md): explicitly posthoc offline
  eligibility comparison and completed-campaign checks.
- [`archive/topic-selection/`](archive/topic-selection/README.md): retained pilots
  and their legacy tests, separated from the active observer.
- [`contrib/recovery/`](contrib/recovery/README.md): peripheral one-use consent
  experiment, with compatibility imports and integrated tests retained.
- [`docs/`](docs/ARCHITECTURE.md): architecture, reproduction, phase records and
  [scenario-extension guide](docs/HOWTO_ADD_SCENARIO.md).

## Developer checks

Use Python 3.11+ for the isolated quality environment:

```sh
python3 -m venv .venv-quality
.venv-quality/bin/python -m pip install -r requirements-quality.txt
make quality QUALITY_PYTHON=.venv-quality/bin/python
```

On Windows, the equivalent commands use `.venv-quality/Scripts/python.exe`:

```powershell
py -3.11 -m venv .venv-quality
.venv-quality/Scripts/python.exe -m pip install -r requirements-quality.txt
.venv-quality/Scripts/python.exe -m ruff check .
.venv-quality/Scripts/python.exe -m ruff format --check .
.venv-quality/Scripts/python.exe -m mypy
```

Ruff covers active core, scripts, analysis, contrib and deployment Python, excluding
archived pilots and immutable data. Strict mypy currently covers **three public
boundary modules**: operation identity, tool discovery and statistics. This is
gradual adoption, not whole-project static verification. CI adds a separate
quality job; local checks do not prove a remote job or new container build passed.
Current phase evidence and test counts are centralized in
[Phase 5 status](docs/PHASE5_STATUS.md); older phase counts describe their recorded
snapshots and are not overwritten.

## Limits, license and contribution

The model is finite and selected scenarios run on loopback, not real Internet
paths or middleboxes. Sessions are fresh: resumption, 0-RTT, pooling, redirects
and terminating proxies are outside the measured scope. The fixtures use RSA
certificates; hybrid key exchange does not make authentication post-quantum.
Wire parsing shares recorded bytes and does not establish independently
captured ground truth. Timing is nondeterministic, and pins age.

Phase 4 container verification, approved compatibility fallback false-block
measurement and the unavailable IEEE artifact comparison remain open. No claim
of production readiness, exhaustive correctness, novelty or publication
acceptance follows from passing tests. See [limitations](limitations.md) and
[human research gates](docs/HUMAN_TODO.md).

Original project code is [MIT licensed](LICENSE); retain third-party notices.
[CITATION.cff](CITATION.cff) requests scholarly attribution without inventing a
paper DOI or release. Read [CONTRIBUTING](CONTRIBUTING.md) and
[SECURITY](SECURITY.md) before contributing or reporting sensitive findings.
