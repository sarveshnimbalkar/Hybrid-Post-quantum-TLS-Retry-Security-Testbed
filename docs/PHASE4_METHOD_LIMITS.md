# Phase 4 posthoc eligibility baseline — 2026-12-06

This is an explicitly **posthoc** methodological sensitivity analysis. It is not
the preregistered comparison, an acquisition change, or a new live measurement.
The frozen `pqc_model/compare_v4.py`, acquisition code, original outputs and tag
remain unchanged by this task. The active N=30 campaign was not read or scored.

The frozen unlinked baseline includes an observed final ServerHello group from
every accepted connection, even a failed handshake, and requires a known group
for every accept before deciding positive receipt. Consequently a failed
ClientHello-only connection followed by the only complete TLS connection can
produce INCONCLUSIVE without actual ambiguity about the eligible group set.

## Bounded alternative

The standalone [analysis implementation](../artifacts/phase4-posthoc/eligible_unlinked.py)
copies the independent comparison validator; it imports no project classifier.
It retains operation membership, wire-to-server connection mapping and handshake
binding, while withholding receipt-to-connection association from policy inference.
The validator still checks connection-local receipt accounting and order for
integrity. This is therefore not a claim to have removed all connection labels
from the raw input or to have independent capture.

Under the existing fresh TLS 1.3, no resumption and no 0-RTT scope, the eligible
set consists of full-handshake connections. A failed connection can be excluded
only with a consistent failed lifecycle, installed pre-parser capture and a
finalized zero-plaintext close. Seeing ServerHello alone does not make a failed
connection eligible. A full handshake with an unknown group remains an unknown
eligible member. Missing/ambiguous mappings or incomplete lifecycle evidence
remain inconclusive.

After validating complete coverage, aggregate zero receipt yields PASS. For
positive aggregate receipt and known groups on every eligible connection, all
allowed groups yield PASS, all disallowed yield VIOLATION, and mixed policy
membership yields INCONCLUSIVE. No receipt-count/cardinality deduction is added.
This rule does not classify completion, duplicates or payload identity.

These deductions depend on trusted fixture records and exhaustive capture within
the declared operation. They do not establish authenticated forensic truth or a
globally minimal evidence specification. They cannot establish that request
linkage is always necessary, or always unnecessary. Mixed complete connections
remain deliberately ambiguous here.

## Closed pilot only

The [retained posthoc output](../artifacts/phase4-posthoc/pilot-eligible-unlinked-2026-12-06.json)
records source/input hashes and both original and new decisions. Actual offline
execution on the seven-row closed feasibility pilot produced:

| Baseline | Rows | Agreements | Inconclusive | False safe | False violation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen unlinked | 7 | 4 | 3 | 0 | 0 |
| Posthoc eligible unlinked | 7 | 7 | 0 | 0 | 0 |

All agreement/error names are relative to the project operation assessor,
**not independent ground truth**. Rows 01 (curl-retry-all-errors), 03 (go-narrow)
and 05 (java-narrow) change from INCONCLUSIVE to PASS, VIOLATION and VIOLATION,
respectively. The other four remain PASS. This seven-row pilot does not estimate
general classifier accuracy or the N=30 campaign outcomes.

The first posthoc pilot attempt incorrectly required a nonexistent per-wire
`complete` field and returned seven inconclusives. It is retained as
`artifacts/phase4-posthoc/pilot-initial-invalid-wire-contract.json`, explicitly an
invalid analysis attempt. The corrected validator uses the existing global wire
completeness and per-connection relay closure contract. The original pilot data
and frozen baseline outputs were never overwritten.

## Verification and reproduction

Ten offline unit cases pass in 0.003 seconds after correction. They cover failed
zero receipt followed by allowed/disallowed positive receipt, failed observed
groups, unknown full-handshake groups, mixed complete groups, missing capture,
all-failed zero receipt, missing capture installation and positive receipt on a
failed handshake. The initial pre-implementation run failed because the new
module did not yet exist. No live tests or network calls were run for this work.

```powershell
python -B -m unittest discover -s artifacts/phase4-posthoc -p test_eligible_unlinked.py
python -B artifacts/phase4-posthoc/run_closed_pilot.py
```

The runner intentionally refuses to overwrite its output; preserve the retained
result or select a new separately labeled output before repeating. The analysis
files live outside the frozen acquisition source. Promoting them later requires
a new dated analysis version retaining both comparisons; this document does not
change preregistration or justify altering the active campaign.

## Settled-sample diagnostic during acquisition

A bounded read-only review inspected only
`runs/00-success-go-retry-ebc09310/evidence.json` from the running campaign,
after that execution had settled. It recorded selected group 4588 and
`serverhello_seen=true`, followed by `relay I/O failed:
ConnectionAbortedError(10053, ...)`. The server recorded a full fresh handshake,
312 plaintext bytes, request acceptance, HTTP 200 and finalized capture.
ClientHello diagnostics and raw trace truncation errors were empty.

The project assessor requires the observation's general error list to be empty
before trusting its group. Offline reassessment reproduced INCONCLUSIVE despite
completed delivery. The Scapy comparison instead accepts parsed group evidence
and relay closure; it does not apply that same general I/O-error gate. Its PASS
therefore does not demonstrate an assessor parser failure. These are different
evidence acceptance criteria, not independent authentication of a true label.

The relay's broad error handler does not identify which socket or operation
failed. Normal teardown, host interference and other causes remain hypotheses;
the record does not establish any one of them. Global wire completeness is a
cleanup/ordering check, not a promise of zero per-connection I/O errors. No policy
violation follows from this sample, and no frozen classifier or acquisition
source was changed. Final aggregate results must retain these disagreements.

## Completed-campaign application — 2026-12-07

The separately prepared source was applied after all 1,980 original attempts
completed. It scored all rows: 1,695 PASS, 231 VIOLATION and 54 INCONCLUSIVE.
Comparison with the project assessor gives 1,806 agreements and no directional
false-safe/false-violation counts. Reference inconclusives remain unresolved;
these zero counts do not establish accuracy against independent ground truth.
The original unlinked baseline retained 452 inconclusives. All 54 remaining
posthoc inconclusives are in the HTTP 503 scenario. This finite alternative
does not exploit receipt-count/cardinality deductions, so those remaining
ambiguities do not prove request linkage is universally necessary.

Source preserved under [analysis/phase4](../analysis/phase4/README.md); raw
originals and separately labelled posthoc output remain under ignored artifacts.
See [measured results](PHASE4_RESULTS.md) and [diagnostics](PHASE4_DIAGNOSTICS.md).
