# Contributing

Contributions should make this research testbed easier to inspect and reproduce.
Start with the [README](README.md), [working-model guide](pqc_model/README.md),
[reproduction guide](docs/REPRODUCIBILITY.md) and [limitations](limitations.md).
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
