# Final independent v1 extraction review

Scope: working-tree evidence_v1.py diff against HEAD f718dcd6; first receipt extraction was reviewed separately. No production edits, network access, or raw evidence used.

No blocking findings. Runtime provenance, wire observation, fault and artifact validators preserve field access order, predicate short-circuiting, validation messages and return identity. The request/response predicates and single-connection predicate retain their original Boolean expressions, including lazy dictionary access. Receipt diagnostics retain their relative order and receipt_start boundary. Delivery mutation still occurs before client-receipt contradictions, and result/reasons references remain shared as before. Aggregation preserves safety precedence, reason ordering, delivery precedence, completion precedence and returned mutable verdict identity. No schema fields or accepted values changed.

The private recursive controller remains structurally unchanged in this diff, preserving its historical recursion exception behavior rather than introducing another stack frame into that path. Helper extraction elsewhere can change traceback frames, but not the reviewed public exception classes/messages or malformed-input classification.

Validation: targeted legacy evidence and controller unittest run passed (3 tests, 7.056 seconds), comparing frozen baseline outputs and exception messages across nested malformed mutations and both available/unavailable provenance branches. The strict_suite run of the same modules also passed: 3 tests in 7.044 seconds, with no skips or expected failures. The initial direct invocation of scripts/check_audit.py failed due to module import path; corrected to importing scripts.check_audit.strict_suite via Python from repository root. This was a test invocation issue, not a product failure.

Limits: this is functional-equivalence and defensive evidence-validation review; no cryptanalytic assessment or new security claim. Arbitrary custom Mapping side effects and traceback-frame identity are outside the ordinary JSON contract.
