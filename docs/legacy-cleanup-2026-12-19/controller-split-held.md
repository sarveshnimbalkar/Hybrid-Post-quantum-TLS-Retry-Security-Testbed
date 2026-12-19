| Finding | Status |
| --- | --- |
| Controller helper split | Not applied; source restored to saved consent-only extraction |
| Reproduction | tests.test_legacy_evidence_cleanup mutates attempt ordinals to huge values, allowing recursive private reassessment to revisit an attempt |
| Difference | Both paths raise RecursionError, but helper call depth changes its message (maximum recursion depth exceeded versus ... in comparison). |
| Evidence | controller-after.log; controller-split-held.patch |
| Published verdict impact | None demonstrated; golden records not rewritten |
| Decision | Exact exception behavior is required; preserve original recursive structure. Characterization test retained without weakening. |
