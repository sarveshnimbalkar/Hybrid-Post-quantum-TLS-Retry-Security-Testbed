# Phase 4 recorded disagreements and unresolved causes

Read-only diagnostic analysis on 2026-12-07 covered all 1,980 completed result
rows and bounded raw evidence samples. Counts below reproduce original records;
they do not revise the preregistered model or relabel the acquisition.

## Exact partition of the 169 model mismatch rows

| Disjoint category | Rows | Recorded explanation |
| --- | ---: | --- |
| Reference safety INCONCLUSIVE | 120 | Wire-capture or ClientHello-corroboration evidence is insufficient |
| Drop / curl-retry completes hybrid retry | 30 | Model predicted failure; actual curl timeout 28 triggers configured retry |
| Success / java-narrow delivers on a classical second attempt | 9 | First-session relay abort, followed by explicitly programmed H-to-C retry |
| HTTP 503 accepted copies 1 versus predicted 2 | 6 | Five java-narrow and one java-retry; underlying interruption cause unresolved |
| Success yields confirmed zero delivery / failed | 3 | Two java-default and one java-guarded; handshake timeout and closed socket |
| Success / java-retry adds a TCP accept only | 1 | Extra retry connection observed; underlying trigger unresolved |

The categories sum to 169. Field mismatches overlap: safety 129, completion 122,
delivery 122, accepted copies 131 and TCP accepts 55. They must not be summed as
independent failed trials. The scenario-valid subset retains 158 mismatch rows.

The systematic curl mismatch is a prediction error. The model in
`pqc_model/evaluate_v3.py` permits `curl-retry` only when `not failure`, while D is
treated as failure. The configured client has `--retry 2`. In
`runs/00-drop-curl-retry-22790f02/evidence.json`, curl reports timeout 28 and one
retry, two TCP sessions select group 4588, one request is accepted and HTTP 200
completes. Availability differs from the model; policy remains satisfied.

The nine Java narrowing outcomes are positive controls. For example,
`runs/07-success-java-narrow-ac48e9ff/evidence.json` records relay 10053 on the
first session, then an explicit wrapper retry from H to C, group 29 and accepted
plaintext. `clients/java/Phase3Client.java` deliberately implements that narrowing
retry policy. This is not a discovered vulnerability in an unmodified default.

Three success/failed evidence records show server handshake timeout, Java
`SocketException: Socket closed`, clean relay error lists and zero accepted
plaintext:

- `runs/00-success-java-guarded-c708f3f2/evidence.json`
- `runs/02-success-java-default-676e183b/evidence.json`
- `runs/09-success-java-default-194dd1bf/evidence.json`

The underlying timeout cause is unknown. The client has a five-second socket
deadline, but temporal causality has not been established from these records.

## Inconclusives and uncertain completion

Of 120 reference inconclusives, 115 contain the reason “wire capture incomplete
or erroneous.” Eight also lack selected wire group. The other five contain a
ClientHello-corroboration reason instead and have empty per-wire error lists.

Of the 120, 89 have unknown delivery and uncertain completion. All 89 are Java
and have client return code 1 with invocation-level `error: null`. Of those,
84 record relay `ConnectionAbortedError(10053, ...)`; the other five have empty
per-wire error lists and the ClientHello-corroboration reason described above.
Their records do not establish error 10053 or its underlying cause. The
subprocess executed and reported an unsuccessful operation; this is distinct
from campaign setup/execution failure.

The five uncertain records without relay error 10053 are:

```text
runs/00-drop-java-guarded-935f3a01/evidence.json
runs/01-success-java-guarded-f21e556f/evidence.json
runs/01-reset-java-default-de1a1556/evidence.json
runs/01-reset-java-retry-60c1fe5e/evidence.json
runs/01-drop-java-guarded-c8d2174b/evidence.json
```

| Configuration | Unknown delivery / uncertain completion |
| --- | ---: |
| java-default | 29 |
| java-narrow | 26 |
| java-retry | 19 |
| java-guarded | 15 |

| Case | Unknown delivery / uncertain completion |
| --- | ---: |
| HTTP 503 | 21 |
| Success | 20 |
| Capability gain | 17 |
| Drop | 15 |
| Reset | 11 |
| Capability loss | 5 |

The reference requires no unresolved reasons before elevating zero delivery to
the operation level. Thus 89 unknown labels are not 89 independently proven
plaintext-delivery failures. The exception does not identify antivirus,
firewall, scheduling or another underlying cause. Those explanations remain
unverified and no host security settings were changed.

The other 31 inconclusives have complete delivery and successful client return
code 0. Their evidence contains 25 relay 10053 and six relay 10054 errors. The
[method limits](PHASE4_METHOD_LIMITS.md) explain why independent extraction can
produce a decisive group label while the reference conservatively abstains.

## Eleven invalid fault scenarios

All eleven are within the 89 uncertain rows. Drop misses occur in java-default
(3), java-retry (2), java-narrow (2) and java-guarded (2). Reset misses occur once
each in java-default and java-retry.

Every invalid fault journal records null connection identity, trigger not seen,
action not applied and zero held bytes. Seven drop journals contain error 10053;
two drop journals have no journal error. Two reset journals have no journal
error and no verified abortive close. All fail ordinal/action/trigger checks.
The underlying cause of the four journals without an error remains unknown.
These attempts are not evidence that the intended fault was successfully tested.

The exact retained evidence paths under `artifacts/phase4-n30/` are:

```text
runs/00-drop-java-default-13d7fdb8/evidence.json
runs/00-drop-java-retry-b882f984/evidence.json
runs/00-drop-java-narrow-3d55e48d/evidence.json
runs/00-drop-java-guarded-935f3a01/evidence.json
runs/01-reset-java-default-de1a1556/evidence.json
runs/01-reset-java-retry-60c1fe5e/evidence.json
runs/01-drop-java-default-8f9e961a/evidence.json
runs/01-drop-java-retry-3bd2692f/evidence.json
runs/01-drop-java-narrow-6afa3ed1/evidence.json
runs/01-drop-java-guarded-c8d2174b/evidence.json
runs/08-drop-java-default-b11ac576/evidence.json
```

## Comparison interpretation

The full-linkage comparator is decisive on all rows, while the reference has 120
inconclusives. The exact reference/comparator pairs are PASS/PASS 1,579,
VIOLATION/VIOLATION 281, INCONCLUSIVE/PASS 116 and INCONCLUSIVE/VIOLATION 4.
Zero directional false-safe and false-violation counts do not resolve those
120 disagreements or establish independent classifier accuracy.

No acquisition/classifier source, predictions or saved results were changed by
this diagnosis. [Measured results](PHASE4_RESULTS.md) retain both all-attempt and
scenario-valid views. Reproducing the OS-level causes needs new, separately
versioned diagnostics with more specific socket-operation logging, not rewriting
the original campaign or attributing errors to sleep without evidence.
