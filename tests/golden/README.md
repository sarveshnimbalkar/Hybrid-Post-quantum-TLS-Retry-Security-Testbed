# Offline behavior invariants

From the repository root, run `python -B scripts/check_golden.py` after each
change. It requires the retained Phase 3 sample bundles and local Phase 4
campaign, plus pinned Scapy 2.6.1. It performs no acquisition or network calls.
Missing inputs, changed artifacts, changed verdicts, scenario checks, extraction,
ablations, model-mismatch objects or posthoc outputs fail the gate.

`invariants.json` was created using `python -B scripts/check_golden.py --record`.
Recording requires a nonexistent target and never overwrites an existing
baseline. Do not delete or regenerate the baseline to accommodate a change.
The 66 Phase 3 and 1,980 Phase 4 observations must reproduce their original
recorded objects before their deterministic output hashes can be recorded.
Posthoc decisions and statistical summaries have their own hashes; source
fingerprints and local absolute paths are deliberately excluded from those
behavior hashes. Input result/evidence hashes remain separate integrity checks.

This establishes agreement with saved project outputs, not independent ground
truth, a new live campaign, acquisition-source attestation or TLS correctness.
The acquisition pin verifier remains separate and unchanged.

Run gate safety tests with
`python -B -m unittest discover -s tests -p test_check_golden.py -v`.
