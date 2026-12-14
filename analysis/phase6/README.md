# Phase 6 source-bound display generator

Scope: offline aggregation of completed E001 campaign rows and original E005 posthoc results. No live experiments, altered historical artifacts, new measurements, or inferential claims.

From repository root:

```powershell
python -B -m unittest discover -s analysis/phase6 -p 'test_*.py'
python analysis/phase6/figure_data.py --output <new-output-directory>
```

The output directory must not exist. It contains `data/` CSV tables and provenance, plus `figures/` standalone SVGs, PNG previews and captions. `--no-plots` avoids the optional Matplotlib import. Delivered copies are under `paper/data/` and `paper/figures/`. Python 3.11.9 and installed Matplotlib 3.10.8 produced these copies; no installation was performed.

The generator verifies raw results and summary file hashes against `independent-integrity-check.json`. Its manifest digest instead uses the project's canonical sorted-key compact UTF-8 JSON representation (matching `pqc_model/policy.py`); the manifest's distinct raw byte hash is recorded separately. Posthoc input hash and original row payload equality are checked. Unknown verdicts, missing scenario validity, duplicate trials, posthoc analysis errors, and existing output directories are rejected. Missing case/configuration cells render MISSING rather than zero. No summary confidence interval is recomputed.

Actual aggregate: 1980 rows; 66 populated cells; each actual n=30; PASS 1579, VIOLATION 281, INCONCLUSIVE 120; 11 invalid-scenario rows retained. Full confusion pairs preserve the 120 reference-INCONCLUSIVE rows and therefore must not be described as independent accuracy validation. Source provenance binds generator hash and exact source hashes. Original posthoc analysis is explicitly not preregistered.

Verification: six synthetic unit tests passed after an initial expected import failure before implementation; real generation succeeded only after respecting the canonical/file-byte manifest distinction. PNG previews were visually inspected for clipping, labels, count annotations and the reference-I row. This agent inspection is not accountable human final-size accessibility/scientific review or venue compliance. Target publisher/width and human approval remain pending. Figures use general provisional sizes, opaque white backgrounds, exact numerical annotations as non-color alternatives, and accessible CSV data.

Workflow: bounded implementation within parent-authorized phase 6 scope, routed through EGM combined. Subsequent fresh-context reviewers checked claims, source records and figure provenance; parent resolution repaired supported findings. This is bounded agent review, not human scientific approval. Scientific-visualization and scientific-writing guidance informed the displays. Source records retain unverified human status.


## Seeded positive control case study

Run `python analysis/phase6/figure_data.py --timeline-only --output <new-directory>` to produce only the new timeline, three CSVs, provenance, caption and case-study Markdown. The first valid reset/go-narrow VIOLATION row in original results order is selected. Source evidence is `artifacts/phase4-n30/runs/00-reset-go-narrow-2f3e460c/evidence.json`, SHA256 `415ba9bd2e5bfa561911d9303bb37cae7b2c244d5c4f60f68f81c4f038b94eaf`. Existing figures/data are untouched. Parent formatting changes require regeneration to rebind the new generator code hash.

Nine tests passed (including timeline offset, missing-accept and nonmonotonic-order tests). The final preview uses separate numbered event rows to keep submillisecond events readable. Timeline event CSV fields: seq, monotonic_ns, offset_ns, offset_ms, connection_id, kind, details_json. First tcp_accept origin is 13548430333900 ns; offsets are fixture monotonic times, not synthetic packet timestamps or client arrival evidence. Fault CSV preserves raw journal monotonic_ns. Connection CSV preserves wire identity/peer port, selected group, relay boundary, plaintext totals, accepted copies and HTTP status. Timeline source provenance records action validity, reset outcomes and scenario validity. Human final-size review remains pending.

## Final bounded checks and claim records

On 2026-12-10 the suite reached 20 passing tests: 15 display/timeline tests and five claim-binding tests. The earlier counts above describe implementation checkpoints. Timeline loading now checks the result-row binding hash, task, canonical manifest and evidence hash; five tampering tests failed before the fix. The selected original evidence passed these checks. Final exports were regenerated after formatting and hardening, binding the current generator hash in both provenance files.

`claim_records.py` checks exact paragraph text hashes, claim population and source-ID bindings. It does not verify scientific truth. For example:

```powershell
python -B analysis/phase6/claim_records.py paper/manuscript.md paper/claims.csv --sources paper/source_manifest.json
```

Use the same command with `paper/formal-model.md` and `paper/formal-model.claims.csv`, or `paper/artifact-appendix.md` and `paper/artifact-appendix.claims.csv`. The optional `--bind` mode creates an unverified registry and refuses to overwrite an existing registry; preserve verification history when revising claims. All 87 current claims remain unverified by a human. See [paper guide](../../paper/README.md) and [status](../../docs/PHASE6_STATUS.md).
