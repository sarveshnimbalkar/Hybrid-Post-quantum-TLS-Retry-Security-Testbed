# Phase 5 engineering status

Phase 5 is implemented locally against baseline `dfca903`. User selected MIT.
The user authorized source publication after a further bug audit on 2026-12-07.
No release tag or raw-evidence publication is authorized. The unrelated
`design_draft.md`, original experiment outputs and local preregistration objects
remain untouched. This is engineering work, not a new measurement campaign.

## Implemented boundaries

- Active observer is `pqc_model/wire.py`; pilots and their four legacy test files
  are under `archive/topic-selection/`, with frozen-child import isolation kept.
- Consent implementation is `contrib/recovery/consent.py`; the original import
  is a compatibility shim. Integrated recovery tests remain in the strict suite.
- Runtime source provenance includes the actual contrib implementation and
  initializers, rather than hashing only its shim.
- MIT license, CITATION.cff, contribution/security guides, scenario-extension
  guidance and limitations now describe the actual research tool.
- README includes the one-command demo, current architecture and RQ mapping.
  Present-tense missing-document and personal installation-path references were
  checked separately from immutable historical records.
- Ruff 0.17.6 formatting/lint covers active core, scripts, analysis, contrib and
  deployment Python (94 files), excluding archived pilots and frozen data.
- Mypy 2.4.1 strictly checks **three** public modules: operation, toolchain and
  statistics. Heterogeneous JSON remains a gradual `Any` boundary, with runtime
  validation and tests. This is not whole-project static verification.
- CI has a separate isolated quality job. `make test` now also runs posthoc
  tests through a strict `--analysis` gate, rejecting skips and empty suites.

## Verification record

Relocation regressions first failed as expected: three failures and one error
across thirteen tests. The subsequent layout/gate/recovery group passed 24 tests;
archived legacy passed 22, including isolated frozen-launch verification.
Archived Python line endings were normalized for clean publication with identical
ASTs; the final legacy recheck passed all 22 tests. A pre-format full model run
passed 330 tests, zero skips, in 231.159 seconds.
Its retained output is explicitly a partial final tail, not a fabricated full log.

The new posthoc CLI gate first failed two subcases because `--analysis` did not
exist; it now passes both normal and skip-rejection cases. The initial 847 Ruff
findings were mostly preexisting formatting/import style, not 847 demonstrated
functional bugs. Safe fixes and formatting were used; no unsafe automatic fixes
or weakened assertions were applied. A lambda helper became an equivalent def.

Current local evidence under ignored `artifacts/phase5/`:

| Check | Status |
| --- | --- |
| Ruff lint | Passed, zero remaining selected-rule findings |
| Ruff format | Passed, 94 files already formatted |
| Strict mypy | Passed, no issues in the three declared modules |
| CFF metadata | Validated against official CFF 1.2.0 JSON Schema |
| CI YAML | Parsed with both quality and testbed jobs; not executed remotely |
| Strict archived legacy suite | 22 tests passed, zero skips; final archive cleanup recheck 2.803 seconds |
| Strict posthoc suite | 19 tests passed, zero skips, 0.085 seconds |
| Final full model suite | 331 tests passed, zero skips, 142.766 seconds |

Quality-tool versions came from official PyPI metadata; the isolated installation
report records fetched distributions/hashes. Dependencies are version-pinned in
`requirements-quality.txt`. They were installed in an ignored local environment,
separate from the MSYS TLS interpreter. An initial attempt preceded completion of
venv pip bootstrapping and failed; installation succeeded after bootstrap finished.

Independent fresh-context reviews found no substantive issue in their inspected
scopes. Runtime review independently passed 25 layout/gate/recovery tests, one
isolated frozen-launcher test and 19 strict posthoc tests. Quality review checked
CI failure propagation, documented typing scope, metadata and local links; it
identified the minor Make portability issue subsequently repaired. These reviews
are scoped evidence, not exhaustive correctness proofs.

## Limits, commands and scorecard

Docker was unavailable in the current Windows command environment. A MinGW
Make executable was discovered and the actual host quality target passed via
`mingw32-make quality` with the isolated quality interpreter. Its initial Unix
`id` noise was reproduced by a failing dry-run regression, then fixed by limiting
identity lookup to Docker execution targets. The final Make quality run is clean.
An updated Docker build and the new remote CI job were not executed here.
Linux/container Phase 4 and compatibility-cost gates remain open. No OS firewall,
trust-store or persistent power settings were changed.

```text
python -B scripts/check_suite.py
python -B scripts/check_suite.py --legacy
python -B scripts/check_suite.py --analysis
python -m ruff check .
python -m ruff format --check .
python -m mypy
```

Use a TLS-capable interpreter for live suites and the isolated quality environment
for tooling; they need not be the same interpreter. See [contribution guide](../CONTRIBUTING.md).

The roadmap's 9/10 target is an aspiration, not a measured score. No validated
numerical rubric exists here, so this evidence-based scorecard uses explicit
states rather than inventing precision:

| Factor | Current assessment and evidence |
| --- | --- |
| Engineering | Improved locally: separated boundaries, license/docs, strict suite gates, formatting/lint and gradual typing; external CI pending |
| Rigor | Existing repeat/mutation/mismatch evidence retained; unknown causes and dependence limits remain |
| Reproducibility | Native checks recorded; updated container/remote CI not yet verified |
| Research value | Conditional: finite comparisons support bounded claims; global minimality is not established |
| Paper | Conditional, Phase 6 not started; research gates remain open |
| Innovation | Conditional on full-text overlap review; no novelty guarantee |
| Impact | Conditional; no adoption, disclosure outcome, DOI or release is claimed |

See [human gates](HUMAN_TODO.md), [limitations](../limitations.md) and
[Phase 5 checklist](PHASE5_CHECKLIST.md). Historical test counts elsewhere refer
to their identified snapshots; new tests do not retroactively alter those runs.

The layout and quality work were saved as separate local commits before the
documentation commit. Publication preserves those separate commits without squashing history.
See the [final authorized bug audit](PHASE5_FINAL_AUDIT.md) for the fresh checks
performed before source publication.
