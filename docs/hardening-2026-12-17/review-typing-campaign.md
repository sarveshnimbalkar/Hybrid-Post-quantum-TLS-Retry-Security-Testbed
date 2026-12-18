# Campaign typing review

No behavior-changing findings in the targeted diff against `f6d1a9aa8f3e058abbda45e94b0ea7c2b85e2d71` for `evaluate_v3.py`, `repeat_v4.py`, `pilot_v4.py`, `fixture_pin_v4.py`, and `capture_v4.py`.

Changes add annotations, record aliases, typed trace mappings, identity casts, explicit re-exports, and narrow Windows stub suppressions. Capture's empty fallback remains eagerly constructed with the same byte values and error list before `pop`. Reviewed validation predicates, verdict/evidence binding, exception handling, retry bounds, future cancellation, and driver lock acquisition/release: their executable branches and ordering are preserved. Pilot parsing retains the same parser call and mutation sequence through an identity cast.

Validation: `.venv-quality/bin/python` with `scripts.check_audit.strict_suite` loading `pqc_model.test_capture_v4`, `pqc_model.test_fixture_pin_v4`, `pqc_model.test_repeat_v4`, `pqc_model.test_evaluate_v3`, and `pqc_model.test_evaluator_characterization` passed 37 tests, with zero skips, failures, or errors. Coverage includes trace limits/isolation, fixture membership, lock exclusion/release, cancellation, durable measurement/resume validation, manifest/runtime binding, and exception characterization.

Limits: targeted source diff review and offline tests only; no raw evidence inspection or network execution. Native provenance/TLS and Windows execution were not established by this review. The host `_ssl` lacks `__file__`; the parent review handles pinned Docker provenance separately. No implementation files were changed.

## Additional tooling CLI finding (held proposal)

Confirmed independently: `scripts/audit_baseline.py:161` resolves `args.python` before passing it to `collect`, whose subprocesses invoke that path with `-m`. On this checkout, `.venv-quality/bin/python -m mypy --version` succeeds (mypy 2.4.1); resolving `sys.executable` selects the base CPython interpreter and the same command exits 1 with `No module named mypy`. Thus a symlink-backed virtual environment can lose its installed quality tools through CLI interpreter resolution. This affects both the default interpreter and an explicitly supplied virtualenv path. Existing `final-tooling-attempt-1` and `final-tooling` reports corroborate failed CLI versus successful direct collection. Limit: local environment reproduction only; no network and no behavioral fix made. Preserving the virtualenv interpreter path is a proposal for separately authorized implementation.
