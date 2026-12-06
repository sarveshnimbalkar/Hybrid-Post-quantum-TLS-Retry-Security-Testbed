# Phase 4 implementation checklist

Baseline `360a301`. User requested the next phase; existing unrelated design
draft is excluded. EGM Combined routes bounded components to implementation and
fresh review. No push, firewall changes, packet drivers or public test targets.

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

Reviewed repeat driver, resume integrity, fixture provenance and temporary idle-sleep request implemented. Final pre-campaign tests: 324 model +22 legacy, zero skips. N=30 remains pending until its tagged run completes; a checked item here does not claim completed full measurements.
