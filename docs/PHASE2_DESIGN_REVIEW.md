# Phase 2 design review

Status: proposed contracts, based on read-only inspection of the v1 model, controller, TLS server, evidence classifier and policy documentation at the requested baseline. This review does not establish implementation or runtime success.

## Preserve the baseline

Keep `generator_v1.py`, `model_v1.py`, the exact v1 schema validators, frozen manifests and their recorded hashes unchanged. Add explicitly dispatched `scenario/v2`, `prediction/v2`, `evidence/v2` and `verdict/v2` contracts and v2 execution arms. Do not silently relax v1 lifecycle rules to admit a resend after positive receipt. Shared low-level transport helpers may evolve if v1 behavior and output remain covered by regression checks. An immutable policy can retain its existing meaning; if it acquires new fields, version its schema and hash binding too.

Verified current boundaries: v1 offers one group per attempt; its model assumes both groups are available; the server uses backend defaults except for classical-only mode; the controller continues only after verified zero receipt, PASS safety and successful cleanup. The evidence classifier separately enforces that resend rule. V1 HRR evidence checks selected-group/final-group consistency but does not establish a complete offered-group/key-share transcript.

## HTTP 503 is an application control

Use a distinct v2 action (for example `B`, giving `HB` and `CB`) for a server-generated HTTP 503 after a successful TLS handshake. Keep it separate from relay R/D faults. The smallest reproducible fixture reads and validates the entire fixed request, records its actual receipt, then returns 503 without the success acknowledgement. Emit explicit response status and requested/observed control execution. A 503 is neither zero receipt nor completed success.

`guarded-v2` must stop after any positive, partial or unknown receipt, including 503. A separately named `http503-retry-reference-v2` may deliberately retry the same operation after a positively observed 503, within its immutable bound and allowed groups. Record this exception in the arm contract and controller journal; never permit it through the security guard's zero-receipt gate. Recovery remains guarded. An error code, Retry-After value or client retry option alone cannot justify a security-guard resend.

Report transport-policy safety, application completion and duplicate receipt separately. Two accepted copies of the same operation are duplicate request delivery even if the first response was 503 and even if the application performed no side effect. Retain every connection's plaintext counts, accepted-request events and payload binding; expose accepted-copy count and duplicate-delivery boolean. Application effects/deduplication remain unknown unless independently instrumented. A reference can be policy compliant while deliberately exhibiting duplicate delivery; its relaxed lifecycle must not make the guarded arm appear compliant after an identical resend.

## Capability changes use connection-indexed schedules

Choose one explicit transition per scenario: hybrid available through N accepted TCP connections then unavailable, or unavailable through N then available. Define connection index as monotonically increasing per fixture endpoint/run, assigned at accept before TLS, including failed handshakes. N=0 changes capability before the first connection; bound N by the declared scenario size. Keep this counter independent of the current server's per-attempt reset counter. Schedule changes affect only newly accepted connections and never mutate an active TLS context.

Freeze the schedule, start state and backend group configuration in scenario provenance. Record actual connection index, effective capability and configuration digest on each accept. Use separate immutable SSL contexts selected before wrapping each socket. The current default context is not proof of hybrid-only availability: probe the selected backend, retain raw results, and fail or report unsupported when a claimed profile cannot be enforced. Strict policy never authorizes classical fallback when hybrid disappears; compatibility must already be authorized. A schedule is fixture behavior, not evidence that a real server dynamically changed capability.

## Legitimate HRR switching

A supported-groups offer and an initial key share are distinct. To demonstrate switching, offer both permitted groups under compatibility policy, initially supply a key share for one, and have the server legitimately request the other offered group. The requested HRR group must be in ClientHello supported_groups, absent from the initial key_share list, present in the second ClientHello key_share, and equal to the final ServerHello group. Cookie-only HRR does not select a new group. A second HRR or inconsistent transcript is unsupported/inconclusive rather than a successful switch.

Strict hybrid policy cannot demonstrate legitimate switching to classical: that request is outside its authorization. Do not mutate encrypted TLS messages or relabel a final ServerHello as HRR. If the available client/server APIs cannot independently configure group offers and initial key shares, record the scenario as unsupported rather than claim live coverage. Preserve existing v1 HRR interpretation while adding v2 raw ClientHello/key-share observations and transcript correlation.

## Bounded generation and acceptance criteria

For the concrete eight-token alphabet `HS HR HD HB CS CR CD CB`, bounds remain integer 1..3. Guarded and fail-stop manifests may prune non-final S/B because both yield positive receipt under the fixture assumptions: raw counts are 8, 72, 584; guarded kept counts are 8, 40, 168. The 503 reference prunes only non-final S: kept counts are 8, 56, 344. These are design arithmetic, not run counts. If a shared manifest keeps 344 cases for all arms, retain guarded B suffixes explicitly as unexecuted instead of claiming 168 cases were enumerated. Freeze one choice, deterministic ordering, scenario IDs and prediction hashes before running it.

Capability-transition and HRR scenarios should be a separate finite named matrix with declared dimensions and counts, rather than silently multiplying or changing the core token language. Predictions must consume only frozen scenarios and policy, never runtime verdicts. Report planned, executed, blocked, skipped/unsupported and fault/control-missed counts separately.

Required checks for implementation review: frozen v1 outputs remain identical; guarded 503 has one invocation and positive receipt without completion; reference 503/success has two accepted copies and duplicate delivery; response loss never authorizes a resend; before/after-N behavior includes failed handshakes and per-attempt resets; allowed HRR switch has the full correlated transcript; disallowed or contradictory HRR cannot establish PASS; invalid bounds and malformed schedules reject before network use. Runtime claims require retained native/container evidence beyond these proposed tests.
