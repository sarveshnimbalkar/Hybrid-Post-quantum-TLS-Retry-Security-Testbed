# Bounded operation controller

[controller.py](../../pqc_model/controller.py) exposes `run_operation(spec, services, approval_provider=None)`. It consumes caller-created `OperationServices`, executes a bounded token script and always closes those services. It returns output path, bundle, verdict, counted attempt records, unexecuted suffix and seeded-control marker. Its `executed_attempts` field counts attempt records, including explicit pre-invocation blocks; inspect `client.started` to count actual client invocations.

The supported arms are `guarded-v1`, `seeded-unguarded-v1` and `fail-stop-v1`. Guarded execution validates requested groups before allocation/invocation. The seeded arm intentionally bypasses that membership guard to test classical delivery against an unchanged strict policy. Fail-stop performs no retry after its first failure. Recovery accepts only guarded execution.

After each invocation the controller closes the attempt relay and pauses the server worker before collecting/assessing evidence. It continues only when safety is PASS, delivery is verified zero, completion is not completed and cleanup succeeded. Positive, partial or unknown receipt stops resend. The policy attempt bound is immutable, and unexecuted tokens do not receive invented server evidence.

Recovery mode has one primary and one original-operation-authorized backup. After verified zero receipt it selects a backup, requests a bound nonce response and consumes valid one-use approval before starting backup transport. Rejection creates explicit no-send attempt evidence. Missing provider/candidate ends the operation. Provider objects implement `request(challenge, deadline)`; the [recovery module](../../pqc_model/recovery.py) supplies `CLIApprovalProvider` and `RecoveryManager` rather than a network approval service.

A backup that is approved but then rejected by the original group policy retains
one attempt plan and explicit no-send policy-block evidence. Approval is not
consumed and no backup client starts on that path.

Artifacts include `client-<ordinal>.json`, current `evidence.json`, final `verdict.json` and per-attempt diagnostics. Exceptions save `controller-error.json` with available snapshots, close services and re-raise; a caller must report execution failure rather than manufacture a verdict.

```powershell
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_controller_v1 -v
& C:\msys64\mingw64\bin\python.exe -m pqc_model.evaluate_v1 --bound 1
```

[test_controller_v1.py](../../pqc_model/test_controller_v1.py) covers live reset/retry, drop/retry, classical guard refusal, seeded violation, stopping after positive receipt, approved backup and rejected backup. Presence of these tests is not a fresh run result; see [validation](../validation/README.md). See [inputs](../inputs/README.md), [faults](../faults/README.md), [evidence](../evidence/README.md) and [recovery](../../pqc_model/docs/recovery/README.md).
