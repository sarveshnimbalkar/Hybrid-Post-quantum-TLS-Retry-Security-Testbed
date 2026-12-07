# Phase 4 implementation checklist

Baseline `360a301`. User requested the next phase; existing unrelated design
draft is excluded. EGM Combined routes bounded components to implementation and
fresh review. The audit did not push, change firewall settings, install packet
drivers or use public test targets. Subsequent source publication was explicitly
authorized on 2026-12-07; generated evidence remains local.

- [x] Add optional raw TLS observation hooks and an opt-in bounded trace relay.
- [x] Implement a Scapy observer without importing the existing TLS parsers.
- [x] Compare observations on identical raw captures; retain per-connection
  linkage/receipt ablations and make missing evidence explicit.
- [x] Implement binomial confidence intervals and actual-code mutation runs.
- [x] Investigate prior-art artifact availability from primary sources.
- [x] Run regression tests and a loopback pilot; document implementation limits.

Full N=30 measurements require a separately frozen/tagged hypothesis manifest
and stable observers first. A pilot or offline reassessment is not that campaign.
The source of requirements is the original Phase 4 research plan. Historical
campaigns and predictions are immutable; no seeded result becomes a finding.

Reviewed repeat driver, resume integrity, fixture provenance and temporary idle-sleep request implemented. Final pre-campaign tests: 324 model +22 legacy, zero skips. The tagged N=30 acquisition subsequently completed: 1,980 recorded verdicts, 11 invalid scenarios and 169 model-mismatch rows. See PHASE4_RESULTS.md; completion is not zero-mismatch acceptance.

- [x] Finish the tagged 1,980-attempt matrix without replacing failed attempts.
- [x] Analyze separately labelled posthoc eligibility baseline, preserving originals.
- [x] Report per-cell variability/intervals and model mismatch causes or unknowns.
- [ ] Measure approved compatibility fallback false blocks (currently null).
- [ ] Verify Phase 4 Linux/container execution.
- [ ] Obtain and evaluate the inaccessible IEEE verifier, or retain the external gate.
