# Offline audit runner

Entry: .venv-quality/bin/python -m scripts.check_audit [--golden]. Defaults to a fresh artifacts/audit/UUID directory; explicit output must also be absent. No dependency installs, acquisition or live TLS tests. Strict audit test discovery targets tests/; coverage worker targets four fixed offline classifier test modules. Both use strict run_suite (reject empty and skipped suites). Coverage report gate remains unchanged at >=90 for each classifier. Mutation controls operate on copies. Golden check is opt-in, read-only local saved-data validation.

Each stage uses selected sys.executable and fixed argument lists via shared audit_baseline.run_tool, persists stdout/stderr/exit status, stops at first failure, and retains report.json. Missing dependencies, launch failures and timeouts fail. Tracked audit source hashes compared before/after. Existing output raises before any writes.

Validation: configured Ruff and format clean; 4 mocked regression tests pass. Full offline runner passed at artifacts/audit/57aad9d2-3fd1-47c5-b1c5-cd2833798d12, including classifier coverage gate and all 3 killed mutation controls. No golden run requested. No production classifier, evidence schema or acquisition changes.

Final gate extension: worker uses local strict_suite with the existing gate conditions plus explicit rejection of expectedFailures and unexpectedSuccesses; established check_suite behavior remains unchanged. Five runner tests pass, including expected-failure control rejection. Entry intentionally documented as module invocation (-m).
