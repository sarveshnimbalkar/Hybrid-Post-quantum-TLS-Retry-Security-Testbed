# v1 observer comparison and reports

`pqc_model/report_v1.py` implements `per_connection_assess(bundle)`,
`compare_observers(bundle, expected=None)`, `compare_expected(observed, expected)`
and `render_report(results, output)`.

Both observers receive defensive copies of exactly the same normalized JSON
bundle and record its canonical SHA-256. Expected labels are compared only
after assessment. Changing those labels changes discrepancy output without
changing a verdict. Hand-authored synthetic fixtures in
`pqc_model/testdata/v1/evidence.json` supply the golden controls; their placeholder
provenance is not evidence that a live TLS exchange occurred.

The strong per-connection baseline independently executes a static fork of the
same connection-witness rules and aggregation. It shares schema validation,
constants and basic ordering/UUID helpers with `evidence_v1`; it does not call
that module's assessor or use its verdict. This reuse is explicit and provides
no implementation-diversity or independent-reproduction claim. The operation
observer additionally validates controller lifecycle order/binding. The
baseline checks explicit pre-invocation block encoding and connection linkage
without requiring the started connection's controller sequence. Missing,
contradictory, orphaned or incomplete witnesses cannot establish PASS. A valid
definite violation can survive an unrelated incomplete attempt. Both observers
use the same receipt, authentication, fresh TLS and completion thresholds.
Identical verdicts on every complete fixture are a valid result.

`compare_observers` returns each verdict, observer input hashes, agreement and,
when supplied, separate expected-label discrepancies. It does not infer that
either observer is superior. Comparisons are local evidence classification,
not additional transport executions.

`render_report` writes `report.json` and escaped `report.html` to the supplied
directory and returns their absolute paths. Records may supply `case_id`, `arm`,
`prediction` and `observed`/`comparison`; all other fields, including ordinal,
execution, mismatch, coverage and elapsed evidence, remain visible in the full
record. Predictions and observed evidence have separate columns. Existing
local `evidence_path`, `bundle_path` or `evidence_paths` become file links;
relative paths resolve from the report directory. Missing paths are marked
unavailable. Strings are HTML-escaped, and caller strings never become raw URL
schemes. The report cannot create transport evidence that its caller omitted.

Run from the repository root:

```powershell
& 'C:/msys64/mingw64/bin/python.exe' -m unittest pqc_model.test_comparison_v1 -v
```

Controls check identical observer input hashes, golden labels, missing evidence,
the controller-lifecycle distinction, assessor independence from the other
observer's callable, expectation separation, HTML escaping and actual links.
Live matrix execution and repeat stability remain the evaluator's responsibility.
