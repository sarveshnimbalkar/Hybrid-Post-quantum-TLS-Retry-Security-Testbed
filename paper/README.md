# Phase 6 paper draft

Start with [the manuscript](manuscript.md): **Bounded-Exhaustive Evaluation of Policy Preservation in Hybrid Post-Quantum TLS Retry Sequences**. This is a local research draft, not a submitted or publication-ready paper. Six to eight typeset pages remain a target until a venue and template are chosen.

The project checks whether a retry sequence preserves the original TLS policy. The finite model is exhaustively enumerated only within its declared bounds. The live experiment covers selected cases and configurations. Seeded narrowing wrappers are positive controls; they are not newly discovered client vulnerabilities.

## Read the parts

- [Formal model](formal-model.md): definitions, bounded scope and observation limits.
- [Artifact appendix](artifact-appendix.md): evidence layout and reproduction boundaries.
- [Related work](related-work.md): accessible full-text comparisons and explicitly unknown IEEE cells.
- [Seeded control case study](case-study.md): a recorded timeline, with fixture event times rather than client receipt timestamps.
- [Figure captions](figures/captions.md), [timeline caption](figures/seeded_timeline_caption.md), and [data provenance](data/provenance.json): figures and their underlying records.
- [Phase 6 status](../docs/PHASE6_STATUS.md) and [architecture](../docs/PHASE_ARCHITECTURES.md): completed checks and remaining work.

## Check and regenerate

From the repository root, run:

```powershell
python -B -m unittest discover -s analysis/phase6 -p 'test_*.py'
python -B analysis/phase6/claim_records.py paper/manuscript.md paper/claims.csv --sources paper/source_manifest.json
python -B analysis/phase6/claim_records.py paper/formal-model.md paper/formal-model.claims.csv --sources paper/source_manifest.json
python -B analysis/phase6/claim_records.py paper/artifact-appendix.md paper/artifact-appendix.claims.csv --sources paper/source_manifest.json
```

The claim checks validate text hashes and evidence-ID bindings. They do not establish the truth of a claim or human approval. See [analysis instructions](../analysis/phase6/README.md) for display regeneration. Regeneration requires the original local campaign artifacts, which are not included merely by publishing code and Markdown. It rejects existing output directories to protect prior exports.

## What still needs a human

All 87 registered claims and 15 source records remain explicitly unverified by a human. The unavailable IEEE comparison, source reading, authorship, contributions, funding, conflicts, ethics requirements, venue selection and AI-policy review remain open. [Research gates](../docs/GATE_TODO.md), [conditional novelty](../docs/NOVELTY_STATUS.md), and [processing record](process-record.md) explain these limits. `manuscript_manifest.json` deliberately sets `submission_ready` to false; human verification gates currently fail as intended.

No global minimal-evidence theorem, universal linkage necessity, independent ground truth, production-readiness guarantee or novelty guarantee follows from this draft. Nothing in this directory authorizes a push, submission or disclosure.
