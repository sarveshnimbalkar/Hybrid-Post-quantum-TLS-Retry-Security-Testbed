# Contributing

Contributions should make this research testbed easier to inspect and reproduce.
Start with the [README](README.md), [documentation index](docs/README.md),
[setup guide](docs/REPRODUCIBILITY.md) and [limitations](limitations.md).
For sensitive reports, follow [SECURITY.md](SECURITY.md).

Use a focused branch and describe the problem, changed behavior, affected scope
and validation in the pull request. Separate observed results from hypotheses.
Provide the exact commit, environment, selected configuration and evidence paths
for empirical claims. A version string alone does not demonstrate negotiated
group capability. Do not claim novelty, independent reproduction, or formal
standards compliance from a passing test suite.

## Local checks

Run from the repository root with a compatible local toolchain:

```sh
python -B scripts/check_suite.py
python -B scripts/check_suite.py --legacy
python -B scripts/check_suite.py --analysis
```

The strict suite gate rejects skips and empty suites. Some tests need the TLS
tools described in the reproduction guide; retain failures and state missing
prerequisites instead of reporting an unexecuted check as passing. Run focused
tests during development, then the relevant strict gates. See the repository's
quality configuration and CI for the current, gradually adopted lint/type scope;
it is not a claim of whole-repository static verification.

Live loopback experiments require separate compatible toolchains and fresh
output directories. They are not implied by documentation-only checks. Do not
install dependencies, run remote experiments, or publish evidence on another
contributor's behalf without authorization.

## Evidence and scenario changes

Follow [How to add a scenario](docs/HOWTO_ADD_SCENARIO.md). Predictors must not
read runtime outcomes to choose expected labels. Preserve mismatches, invalid
scenarios, errors and inconclusives; investigate before changing an expectation.
An intentional model correction needs a written rationale and regression case.

Frozen manifests, original raw evidence, original prediction records and
preregistration tags are immutable historical records. New scenarios, changed
acquisition code or changed hypotheses need a separate campaign with a new
manifest and separately labeled results. A posthoc analysis must identify its
inputs and code hashes and retain the original comparison.

Active TLS observation lives in `pqc_model/wire.py`; historical topic-selection
material lives under `archive/topic-selection/`. Optional backup-recovery tools
live under `contrib/recovery/`, with compatibility imports retained for existing
callers. Keep archive and compatibility boundaries explicit when editing code.

Use only synthetic payloads and loopback fixtures. Do not commit generated raw
campaign artifacts, local executables, private keys, credentials or machine-local
paths as portable configuration. Small reviewed synthetic examples can document
formats. Preserve third-party notices and attribution; the project's MIT license
does not relicense third-party code or dependencies.

## Formatting and types

Use a separate Python 3.11+ environment for developer tools. It need not be the
TLS-capable interpreter used for live experiments.

```sh
python3 -m venv .venv-quality
.venv-quality/bin/python -m pip install -r requirements-quality.txt
make quality QUALITY_PYTHON=.venv-quality/bin/python
```

On Windows, use `.venv-quality/Scripts/python.exe` and run:

```powershell
.venv-quality/Scripts/python.exe -m ruff check .
.venv-quality/Scripts/python.exe -m ruff format --check .
.venv-quality/Scripts/python.exe -m mypy
```

Ruff covers active Python code, excluding archives and immutable data. Strict
mypy covers three boundary modules: operation identity, tool discovery, and
statistics. This is gradual typing, not whole-project verification.

## Documentation ownership

Keep one primary home for each topic: [README](README.md) for orientation,
[setup](docs/REPRODUCIBILITY.md) for commands,
[architecture](docs/ARCHITECTURE.md) for component relationships,
[reference](docs/REFERENCE.md) for detailed v1 contracts, and
[results](docs/RESULTS.md) for findings. Link to the owning guide rather than
adding another introductory README. Directory READMEs should explain their
directory's purpose and link onward. Check paths and anchors when moving a guide.

## Publication and evidence

Published source includes tests, module documentation, synthetic fixtures,
runner configuration, and selected historical verification records. Full
generated campaigns, dependency downloads, local tools, private keys, and local
preregistration tags are excluded unless explicitly selected for publication.
The [recorded example](examples/README.md) identifies the retained sample.

Historical paths and counts describe their original source and environment.
They are not fresh results for the current checkout. Recreate disposable test
certificates; do not reuse old fixture keys or install fixture trust globally.
