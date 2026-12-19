# Final controller refinement review

No preservation defect found in the final extraction relative to 14d0e932.

Reviewed evaluation order for plan details, prior termination, lifecycle filtering, terminal checks, and the prior receipt scalar predicate. Expressions retain their short circuit order; the predicate returns the original truthy or falsey operand rather than coercing it. The initial ordering call and recursive assessment remain inline.

Additional differential probe compared the full frozen baseline with the working controller across recursion limits 80, 120, and 200, every caller depth from zero through limit minus 13, started values False, True, 0, 1, empty string, empty list, and empty dict, and ordinals 1 and 2. All 5,096 comparisons matched returned reason lists and block flags or exception class and exact text. This includes near limit nonrecursive and recursive paths. The existing controller differential tests also passed (2 tests).

The audit command ` .venv-quality/bin/python -m scripts.check_audit` returned passed=true, using its strict suite gate. Initial direct script invocation failed import resolution; module invocation succeeded. That command unexpectedly generated its standard audit output directory under artifacts/audit; no source edits were made. This review document is the only intentional edit.

Limits: ordinary dictionary/list evidence and these depth limits do not establish equivalence for adversarial custom mapping objects, tracing hooks, or every interpreter recursion boundary. No network or cryptanalytic work was performed.

## Incremental consent extraction review

No defect found in `_backup_consent_witness` and the caller’s lazy `_consent_nonce_used_once` check. Request, decision, consumption, sequence and expiry accesses retain baseline order. A false prefix skips the global event scan; a true prefix performs that scan at the original helper depth. The sum expression still accesses consumption details only after its kind comparison succeeds. Existing code has no intervening evidence mutation between witness return and scan.

Added independent valid-backup differential checks at recursion limits 80, 120, 200 and 300, every caller depth zero through limit minus 13: all 652 comparisons matched the full frozen baseline, including exception class and text. The updated controller suite passed all 3 tests, including scalar mutations and duplicate nonce checks. No source edits or additional audit artifacts were made for this incremental review. Arbitrary custom mappings and interpreter hooks remain outside this evidence.
