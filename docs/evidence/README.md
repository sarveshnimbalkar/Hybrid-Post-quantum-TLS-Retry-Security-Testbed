# Evidence and verdict boundary

[evidence_v1.py](../../pqc_model/evidence_v1.py) classifies normalized `evidence/v1` records independently of predicted labels. `validate_bundle(bundle)` checks exact schema, identity and structural types; `assess(bundle)` returns `verdict/v1` and converts malformed/unsupported evidence into `INCONCLUSIVE`, not success. It records reasons and per-attempt outcomes.

A bundle contains the frozen operation, policy, registry, environment/source hashes, attempts, controller events, artifact manifest and cleanup status. Each attempt contains client diagnostics, server lifecycle/plaintext events, wire final ServerHello observations and optional fault journal. Server/wire records are correlated using a dedicated attempt and relay upstream local port matched to the accepted peer port; ports alone are not durable connection identities. HRR requested groups are distinct from final negotiation.

If an HRR records a selected key-share group and a final ServerHello is observed,
their group IDs must agree. A mismatch is inconsistent evidence and cannot
establish PASS. Cookie-only HRR has no selected group; a failed handshake may
have no final ServerHello. Those cases do not create a group contradiction.
The execution comparator validates this shared evidence schema before claiming
that a recorded path matches its prediction.

| Output | Meaning |
|---|---|
| `safety=PASS` | Complete accounting establishes verified zero receipt or policy-compliant positive receipt for every attempt |
| `safety=VIOLATION` | Corroborated positive plaintext receipt used a disallowed final group or demonstrably rejected identity |
| `safety=INCONCLUSIVE` | Required evidence is absent, inconsistent, unsupported or incomplete |
| `delivery=zero/partial/complete/unknown` | Receipt at the local server application-read boundary |
| `completion=completed/blocked/failed/uncertain` | Acknowledged completion, pre-invocation block, failure, or possible receipt without established completion |

Zero requires complete closed capture of every application read, or explicit fully encoded pre-invocation refusal. A missing body, error, timeout or absent log does not establish zero. This says nothing about ciphertext or client buffers. Positive receipt requires matching client/wire group evidence and identity evidence; metadata `ssl_verify_result=0` alone is insufficient. A compliant receipt can be `PASS/uncertain` when acknowledgement is lost. A definite violation on one valid witness survives unrelated incomplete attempts.

`adapt_m1(result, source_path=None)` preserves the raw source/hash as `m1-import/v1` with `coverage=body_only`. It does not upgrade M1 coverage into all-byte proof and is not an `evidence/v1` assessment input.

When a source path is supplied, its parsed JSON must match the embedded record
under canonical JSON comparison; mismatches, malformed JSON and nonfinite
numbers are rejected. Key order and whitespace may differ, while booleans,
integers and floats retain their distinct JSON representations. The source hash
still covers the original file bytes. Without a path, the hash covers compact
sorted-key UTF-8 JSON of the detached record.

```powershell
& C:\msys64\mingw64\bin\python.exe -c "import json; from pathlib import Path; from pqc_model.evidence_v1 import assess; cases=json.loads(Path('pqc_model/testdata/v1/evidence.json').read_text())['cases']; print(json.dumps(assess(cases[0]['bundle']), indent=2))"
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_contract_v1 pqc_model.test_comparison_v1 -v
```

The checked-in file is a collection of synthetic hand-authored cases, not recorded live transfers; the command selects its first bundle. Expected labels remain separate inputs to [report comparison](../reporting/README.md), never evidence.
