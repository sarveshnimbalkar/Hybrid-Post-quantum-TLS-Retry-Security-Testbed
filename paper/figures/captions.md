# Provisional manuscript display captions

## Figure 1: configuration heatmap
All 1980 completed saved campaign rows, aggregated into 66 case/configuration cells; each annotation reports observed VIOLATION (V), INCONCLUSIVE (I), actual n, and invalid-scenario count (!) when nonzero. Color is V/n, with a fixed 0–1 scale; numbers supply redundant cues. PASS is n−V−I and is explicitly exported in `../data/configuration_counts.csv`. Invalid scenarios are retained, not silently excluded. Zero V does not establish safety; I indicates insufficient evidence. These are descriptive counts in one local campaign, not new measurements or independent replications. No confidence intervals are plotted. Evidence E001: `artifacts/phase4-n30/results.json`; source hashes, manifest/summary integrity bindings and transformation-code hash are in `../data/provenance.json`. Code: `analysis/phase6/figure_data.py`, `aggregate_cells` and `generate`. No image manipulation beyond plotting counts.

Configuration columns: C1 = curl-default-retries; C2 = curl-retry; C3 = curl-retry-all-errors; C4 = go-default; C5 = go-retry; C6 = go-narrow; C7 = go-guarded; C8 = java-default; C9 = java-retry; C10 = java-narrow; C11 = java-guarded.

Alt text: Six-by-eleven annotated heatmap of observed violation and inconclusive counts, with actual denominators and invalid scenario flags; exact PASS, VIOLATION, INCONCLUSIVE and invalid counts are in the accessible CSV.

## Figure 2: project assessor reference cross-tabs
Each panel includes all 1980 saved rows and all nine pairs of P (PASS), V (VIOLATION), and I (INCONCLUSIVE), including the reference-I row. Rows are the project operation assessor's observed verdict; columns are the frozen full-linkage analysis, frozen without-linkage analysis, and the original posthoc eligible-unlinked analysis. The reference is not independent ground truth; these displays are agreement cross-tabs, not an accuracy validation. Posthoc is explicitly not preregistered. Invalid scenario rows are retained in every panel. Common color scale encodes raw pair counts; annotations state exact counts and row denominators. No uncertainty intervals, filtering, normalization, or inferential comparisons. E001 and E005: `artifacts/phase4-n30/results.json` and `artifacts/phase4-posthoc/n30-eligible-2026-12-07/results.json`. Exact pairs: `../data/confusion_counts.csv`. Source hashes and code binding: `../data/provenance.json`; code: `analysis/phase6/figure_data.py`, `confusion` and `generate`.

Alt text: Three annotated three-by-three count tables compare frozen and posthoc analyses against the project assessor, preserving inconclusive reference cases in each panel. Accessible CSV contains all 27 counts.

Both figures are provisional general manuscript exports; target venue requirements and accountable human final-size scientific/accessibility review remain pending. Created locally by Codex from existing artifacts; no external images reused.
