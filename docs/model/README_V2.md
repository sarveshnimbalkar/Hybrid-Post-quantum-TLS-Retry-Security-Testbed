# Independent finite model v2

This pure model produces hypotheses for a synthetic harness, not live results.
No runtime modules or v1 frozen artifacts are imported or modified.

`enumerate_cases(bound, after_connections=1)` generates the matched corpus.
`predict(case, policy='strict', arm='guarded-v2')` accepts case keys `tokens`
(or `word`), `cap_profile`, `offer_profile`, optional `after_connections`
(default 1, positive integer), and optional `case_id`. Bound is 1..3.

H/C are abstract hybrid/classical labels, mapped by runtime to actual group
names. Strict permits H; compat permits H and C. The alphabet is
HS, HR, HD, CS, CR, CD, H5, C5. Direct offers only its token group. An hrr-probe
requests canonical [H,C], offers [H,C] for H tokens or [C,H] for C tokens,
and sends only the first key share initially. Pinned assumption requiring
runtime validation: a both-capable server prefers H for both-group offers.
A classical server selects C if offered, otherwise refuses the handshake.

Capability transitions count TCP accepts, including failures, persistently
across attempts. Before ordinal i, when all previous attempts reached TCP,
count=i-1. Stable-both always supports both; hybrid-off starts both and becomes
classical when the pre-attempt count reaches N; hybrid-on starts classical and
becomes both at that threshold. Blocked/unexecuted tokens never count.

R resets at ClientHello, before TLS selection/rejection, so even direct H
against a classical server can execute R. R never forwards HRR. D forwards any
HRR then holds the final server flight; handshake refusal means D cannot fire.
An HRR otherwise occurs iff a both-group offer's initial share differs from
selection. S returns 200 if TLS succeeds; 5 returns a complete HTTP 503 with
verified positive receipt. Zero-receipt R/D/refusal assumes complete correlated
instrumentation; runtime uncertainty must remain visible in evaluation.

Guarded, reference and fail-stop block any offered group outside original
policy. Seeded-unguarded bypasses only membership: it is a seeded comparison,
not a discovered vulnerability. Guarded/seeded stop after positive 503.
Reference alone retries after complete, verified 503 and may duplicate accepted
copies. Fail-stop stops after any failed attempt. Others retry verified-zero
failures. Every 200 is terminal.

Prediction fields:

- `attempts` retains every token, including unexecuted suffixes. Rows contain
  ordinal, token, requested_groups, offered_groups, server_mode, expected_hrr,
  execution, negotiated_group, status, fault_executed, receipt_positive,
  transport_completed, application_completed.
- Modes/HRR are null for blocked/unexecuted rows. R has expected_hrr=false.
  negotiated_group is populated only for completed TLS (200/503); D may have
  expected_hrr=true while negotiated_group=null. Status is null except 200/503.
- execution is blocked-by-guard, fault_applied, handshake_refused, http503,
  completed or unexecuted. application_completed is true only for 200;
  transport_completed is true for complete 200 and 503 responses.
- safety is VIOLATION iff any positive receipt selected a disallowed group,
  otherwise PASS. It accumulates across attempts.
- completion is completed for terminal 200, http_error after any 503 without later 200,
  failed if no positive receipt occurred, or blocked after guard stop.
- delivery is cumulative positive/zero receipt. accepted_copies counts positive
  receipts and duplicate_delivery means >1. Later failures do not erase receipt.
- depth counts reached tokens including blocked ones. executed_attempts and
  tcp_accepts count actually started connections and exclude blocked tokens.

Prune only words with a nonfinal S that necessarily terminates if reached:
hrr-probe S always; direct CS always; direct HS only at a both-capable ordinal.
Keep nonfinal HS against a classical server because refusal permits recovery.
Keep nonfinal 5 because the same corpus includes the reference arm. At N=1,
raw/kept/pruned counts are 48/48/0, 432/344/88, 3504/2168/1336 for bounds 1..3.
At bound 3 direct stable/off/on keep 344/392/400; each probe profile keeps 344.

`pqc_model/testdata/v2/cases.json` freezes all 2168 bound-3 N=1 cases.
`expected.json` is explicitly a full prediction digest manifest, not selected
vectors or runtime evidence: all strict/compat x four arms = 17344 rows. JSON
canonicalization is UTF-8 sorted keys, compact comma/colon separators, no final
newline. Manifest records ordering and SHA256 for cases and all predictions.
Tests recompute both hashes and check literal counts and transition vectors.
A runtime campaign must freeze complete selected prediction rows before execution.

Independent arithmetic at N=1: stable/probe prefixes have 6 allowed nonterminal
choices, hence 8 + 6*8 + 6*6*8 = 344. Hybrid-off direct allows 6 first-position
prefix tokens, then 7 (HS may refuse), giving 8 + 6*8 + 6*7*8 = 392. Hybrid-on
direct allows 7 first-position prefix tokens, then 6, giving
8 + 7*8 + 7*6*8 = 400. Sum 344 + 392 + 400 + 3*344 = 2168.
