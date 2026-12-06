# Authorized evidence repair

Baseline `c81d968`. User explicitly requested these fixes. Preserve historical
campaigns and the untracked design draft. No pushes or firewall changes.

- [x] Regression tests: contradictory group shares, foreign attempts, typed flags.
- [x] Fail-closed evidence validation in `evidence_v3.py`.
- [x] Offline reassessment, full suites, fresh scoped review.
- [x] Separate repair report; do not rewrite frozen experiment records.
