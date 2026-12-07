# Phase 4 verification records

The locally retained JSON and log files in this directory describe the feasibility pilot, selected
source mutations, suspended one-pass diagnostic and pre-campaign tests. They are
historical records, not the full N=30 raw evidence archive.

The frozen acquisition source passed 324 model tests and 22 legacy tests before
the full run. On 2026-12-07, completed-campaign verification checked all 1,980
saved artifact/execution bindings, source/runtime/dependency pins, original
manifest/tag binding, exact JSON-normalized summary recomputation and 66 unique
case/configuration cells with thirty recorded verdicts each. The local report
is `artifacts/phase4-n30/independent-integrity-check.json`; its verifier and log
are under `artifacts/phase4-posthoc/`.

Fifteen focused posthoc analysis tests passed after preserving the analysis code
under `analysis/phase4/`. Local Markdown links and `git diff --check` passed.
The [measured report](../PHASE4_RESULTS.md) retains invalid scenarios,
inconclusives, original model disagreements and open verification gates.
Raw evidence remains local and ignored; disposable setup keys must not be
published. Source publication includes this guide, not the generated JSON/log
files or local preregistration tags.

Fresh-context results review independently reproduced configuration totals,
comparison tables, posthoc denominators, variability, latency summaries and
manifest/result hashes. It caught an overgeneralized error attribution; parent
verification also corrected the related reason count. Follow-up inspection of
all 120 inconclusive envelopes verified 115 wire-capture reasons versus five
ClientHello-only reasons, and 84 recorded relay-10053 errors among 89 uncertain
rows. The corrected diagnostics received no further findings in that bounded
review. This is scoped review evidence, not proof of exhaustive correctness.

The later [code bug audit](../PHASE4_BUG_AUDIT.md) added failing regressions and
repaired parser/input-validation issues. Its final current-source checks passed
327 model, 22 legacy and 19 posthoc tests. Original campaign outputs and frozen
source records remain unchanged; full offline reassessment found no outcome
changes. Current repaired source is distinct from the original acquisition tag.
