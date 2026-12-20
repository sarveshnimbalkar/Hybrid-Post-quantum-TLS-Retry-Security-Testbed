<p align="center">
  <img src="docs/assets/overview.svg" alt="TLS Retry Testbed: inject a failure, observe the retry, check the original security policy" width="100%">
</p>

<h1 align="center">Hybrid Post-Quantum TLS Retry Testbed</h1>

<p align="center">
  <strong>Does a failed connection change the security of the next attempt?</strong><br>
  A local research tool for testing TLS retries, collecting evidence, and checking policy.
</p>

<p align="center">
  <a href="docs/PORTABLE_NORMAL_SETUP.md">Normal Windows/Mac setup</a> ·
  <a href="docs/REPRODUCIBILITY.md">Run it</a> ·
  <a href="docs/ARCHITECTURE.md">Understand it</a> ·
  <a href="docs/RESULTS.md">Read the findings</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

## Why this exists

A request fails. Your application retries. Did that retry keep the original
cryptographic requirements? Did the server already receive any of the request?

This testbed makes selected failures repeatable, records what the client and
server observed, and checks the resulting operation against its original policy.
It is intended for researchers, students, and developers testing retry code.

**The experiments use synthetic data and local servers.** The tool does not
secure your browser or scan arbitrary Internet services.

## Try it

On **Linux**, install Docker Engine, the Compose plugin, Make, and Git. Then:

```sh
git clone https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed.git
cd Hybrid-Post-quantum-TLS-Retry-Security-Testbed
make demo
```

Open `artifacts/demo/<run-id>/report.html`. The first build downloads the
toolchain; the experiment itself runs without external networking.

| I want to… | Command |
| --- | --- |
| Run the small curl demonstration | `make demo` |
| Run all three strict test suites | `make test` |
| Run a larger v1 campaign | `make campaign BOUND=2 REPEATS=1` |

**Windows or native Linux?** Follow the [setup guide](docs/REPRODUCIBILITY.md#native-setup).
Windows has an [all-in-one runner](scripts/run_all.ps1) for tests, a small curl
campaign, and its result check. A TLS-capable toolchain is required.

## How it works

```mermaid
flowchart LR
    A["Define request + policy"] --> B["Run client through fault relay"]
    B --> C["Capture connection + server receipt"]
    C --> D["Check evidence against policy"]
    D --> E["Save JSON + HTML report"]
```

The quick demo uses **curl**. Separate experiments cover selected **Go** and
**Java / SunJSSE** configurations. Predictions are recorded before experiments;
differences between predictions and measurements stay visible.

| Report label | How to read it |
| --- | --- |
| **PASS** | Evidence supports compliant receipt or verified zero receipt. The request may still have failed. |
| **VIOLATION** | Corroborated receipt broke the declared policy. |
| **INCONCLUSIVE** | The available evidence cannot support a definite verdict. |

Some wrappers intentionally weaken their group selection to test detection.
Those **seeded controls are not discoveries of vulnerabilities in library defaults**.

## What the experiments found

The recorded repeat study contains **1,980 attempts** across six selected cases
and eleven configurations. It retained **11 invalid fault scenarios**,
**120 reference inconclusives**, and **169 prediction-mismatch rows**.
All 281 reference violations occurred in deliberately narrowing wrappers.

These are historical measurements of a specific source and environment.
Read [results and open questions](docs/RESULTS.md) for their meaning and limits.

## Find your way around

| Path | Purpose |
| --- | --- |
| [`pqc_model/`](pqc_model/README.md) | Runtime, models, evidence checks, reports, and core tests |
| [`clients/`](clients/README.md) | Go and Java experiment clients |
| [`docs/`](docs/README.md) | Setup, architecture, technical reference, and research records |
| [`analysis/phase4/`](analysis/phase4/README.md) | Posthoc analysis of recorded campaigns |
| [`examples/`](examples/README.md) | Selected recorded examples |
| [`contrib/recovery/`](contrib/recovery/README.md) | Optional backup-approval experiment |
| [`archive/`](archive/topic-selection/README.md) | Historical pilots; outside the active implementation |

## Scope and contribution

This is a bounded research testbed. It does not establish universal TLS security,
production readiness, or research novelty. Experiments use fresh sessions and RSA
certificates; hybrid key exchange does not make authentication post-quantum.
See the [limitations](limitations.md) before making claims from the results.

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) ·
[Security reports](SECURITY.md) · [Citation metadata](CITATION.cff)
