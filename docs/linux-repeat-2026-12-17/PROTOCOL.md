# Linux ARM64 technical repeat validation

Fresh Linux execution of the maintained six-case, eleven-configuration matrix:
30 attempts per cell, 1,980 declared tasks, concurrency three. Original predictions
are byte-value-equivalent to the retained Windows manifest; they are not revised
to match observed outcomes. Prior Windows results and Linux capability controls
are known, so this is not blind replication.

The optional pinned phase3 Docker image runs with networking disabled, read-only
root/source and dropped capabilities. The Linux-only preparation wrapper changes
only the fresh execution_conditions description before this manifest is committed.
No host idle-sleep prevention or power-plan change is made; suspension is possible.

An unsigned annotated LOCAL tag binds the exact manifest bytes before measurement.
No tag or commit is pushed. The driver validates code/runtime/dependency/fixture
hashes before and after. Output is fresh; interruptions retain partial or unknown
attempts without replacing them. Resume uses the identical manifest/tag/source.

Report all attempted tasks, failures, invalid fault scenarios, inconclusives and
prediction mismatches. Show scenario-valid and all-attempt populations separately.
Wilson intervals/flake rates are descriptive; shared-host/concurrent repeats do
not establish independence. OS, CPU and virtualization differences are confounded:
Linux outcomes cannot establish the cause of historical Windows Java errors.

This validation does not measure compatibility false blocks or causal guard cost,
establish independent capture ground truth, or authorize paper/publication work.
