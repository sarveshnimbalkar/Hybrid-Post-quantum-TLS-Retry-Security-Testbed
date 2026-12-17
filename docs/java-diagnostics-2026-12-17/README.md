# Java socket diagnostic harness

This optional engineering tool prepares the next Windows investigation. It does
not identify the cause of the historical Windows failures. Production Java,
runner deadlines, classifiers, schemas, predictions and saved studies are unchanged.

| Item | Verified state |
| --- | --- |
| Scope | success/reset/drop/http503; Java default/retry; ordinary/JSSE trace |
| Schedule | Sequential; trace order alternates between repeats; fresh operation per run |
| Final Linux smoke | 16/16 observations; zero harness/process errors, invalid scenarios or missing JSON objects |
| Source binding | Model, client/toolchain, registry and harness hashes identical before/after |
| Unit tests | Six pass; both independent-review findings reproduced before correction |
| Pinned core regression | 364 tests pass, zero skips |
| Offline audit | Property/coverage/mutation/original golden gate passes unchanged |
| Remaining | Original Windows execution and causal attribution; approved-fallback/guard-cost study |

Use the existing pinned Linux image for a smoke check, with a fresh output path:

```sh
PQC_RUN_UID=501 PQC_RUN_GID=20 docker compose -f compose.phase3-linux.yaml run --rm phase3 \
  python3 -B -m scripts.diagnose_java \
  --registry /workspace/artifacts/phase3-linux/verified-2026-12-16/phase3-registry.json \
  --output /workspace/artifacts/java-diagnostics-2026-12-17/new-smoke --repeats 1
```

On the original Windows host, use its supported Python (>=3.11), existing
eleven-client registry and admitted OpenSSL/curl/JDK toolchains. Set PQC_CURL and
PQC_OPENSSL to the exact original executable paths before starting Python if
PATH would select other tools. Do not rebuild or replace the original runtime
before recording its identity. The command uses native paths and no shell:

```powershell
python -m scripts.diagnose_java --registry C:\testbed\phase3-registry.json `
  --output C:\testbed\artifacts\java-diagnostic-fresh --repeats 1
```

One repeat is a smoke check, not a rate estimate. For a separately declared
exploratory collection, `--repeats 30` schedules 480 runs (30 per diagnostic cell).
Do not call this a preregistered replication or use it to replace historical rows.
The tool performs no capability admission. Successful JSON parsing, expected
client errors and the diagnostic exit code do not establish client safety.

Each intent is saved before execution; each completed row is saved separately.
Setup/measurement errors, invalid fault scenarios, Python process timeouts and
invalid/missing JSON objects fail the completion gate. Expected Java exceptions
from deliberately injected faults remain observations. The summary records
process errors separately from the unchanged Java attempt errors. A JSON object
is recorded as an object, without asserting full client-schema validity.
Interrupted intents remain available; reruns require new output directories.
Stable operator-owned parent directories are required; this is not a hostile
filesystem sandbox. Source binding does not resolve the shared-library closure.

For diagnosis, compare actual fault validation, local port, TLS protocol, Java
attempt error and process timeout. `Socket closed` alone cannot distinguish the
Java five-second deadline from another close. JSSE tracing adds only
`-Djavax.net.debug=ssl:handshake`; it may alter scheduling and latency. Alternating
its order does not establish an independent randomized causal timing experiment.

Final smoke aggregates are retained under
`artifacts/java-diagnostics-2026-12-17/final-smoke/`; raw per-run files are local.
Disposable private keys are excluded from commits. Historical studies and the
first smoke output are retained. See `review.md`, `review-final.md`, regression
logs and `final-gates/report.json`. Paper writing and publication remain on hold.
