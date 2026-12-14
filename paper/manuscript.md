# Bounded-Exhaustive Evaluation of Policy Preservation in Hybrid Post-Quantum TLS Retry Sequences

**Working draft — not submission-ready.** Prepared for the project owner; human authorship, source verification and declarations remain pending. The title refers to enumeration of the declared finite model, not exhaustive testing of TLS implementations. Short-paper scope is targeted; no typeset page count has been verified. [claim:C001] [evidence:E007]

## Abstract

Hybrid key exchange is only useful to an application policy if the sessions carrying its request satisfy that policy. We study the evidence needed to judge such delivery across retries, separating operation safety, delivery and completion. A finite model enumerates 2,168 retained cases and 17,344 policy/arm predictions at depth three; the live study instead selects six cases and eleven named client configurations. Thirty attempts per cell yield 1,980 records: the project assessor returns 1,579 PASS, 281 VIOLATION and 120 INCONCLUSIVE, with eleven invalid fault scenarios retained. All reference violations occur in explicitly narrowing Go/Java wrappers, rather than establishing vulnerabilities in client defaults. A frozen unlinked checker abstains on 452 rows; a separately labelled posthoc eligibility rule reduces that count to 54. Its remaining ambiguities do not prove linkage necessary: stronger count-based deductions are untested. Linked comparison is decisive on the assessor's 120 inconclusives, demonstrating differing evidence acceptance rather than independent accuracy. We retain 169 model-mismatch rows and report descriptive uncertainty, invalid scenarios and unknown causes. The result is a bounded evidence characterization with negative findings, not a globally minimal evidence theorem, new attack, verifier or guard. Related-work overlap and unavailable full-text review keep novelty provisional. [claim:C002] [evidence:E001,E002,E003,E004,E005]

## 1. Introduction

An application may authorize only a hybrid TLS key-exchange group for a particular operation. A successful connection alone then says too little: it matters which session carried request-associated plaintext, whether it belonged to the original operation, and whether its selected group remained authorized. Retrying an error is not intrinsically a policy violation, while completing an HTTP transaction does not by itself demonstrate policy preservation. The distinction motivates an operation-level question rather than treating each successful handshake as the entire object of analysis. [claim:C003] [evidence:E003]

The confidentiality motivation is conditional. ML-KEM is standardized as a key-encapsulation mechanism whose security is believed to withstand quantum-capable adversaries under its stated assumptions. If a deployment requires hybrid agreement for that reason, later classical delivery would remove the required property for those bytes. This study does not implement a quantum attack, predict its arrival or establish a break in TLS negotiation. Our fixture still uses RSA certificates, so hybrid key exchange does not establish post-quantum authentication. [claim:C004] [evidence:E006,E003]

The concrete policy counterexample is application-induced: a wrapper first offers hybrid-only, encounters failure, then explicitly selects a classical group on a subsequent session. If request-associated plaintext crosses the server TLS boundary there, it violates the original hybrid-only policy even though the later handshake may be authenticated. We deliberately programmed narrowing wrappers as positive controls. They must not be described as attacks discovered in an unmodified client default, or as an on-path adversary successfully rewriting a protected handshake. [claim:C005] [evidence:E003,E004]

Our headline question, RQ2, is what evidence supports an operation verdict and how much of the apparent need for linkage comes from a particular decision rule. RQ1 asks which selected configurations preserve the original policy; RQ4 asks where the model disagrees with executions. RQ3 is a shorter control question about observed prevention and availability, with a cost boundary: invocation times are measured, but causal guard overhead and approved compatibility fallback false blocks are not. [claim:C006] [evidence:E001,E003,E004,E005]

The bounded contributions are a formalized operation predicate, a reproducible finite generator with explicit pruning, a named cross-stack configuration map, and finite evidence/linkage comparisons with retained counterevidence. The one-command source artifact supports a small demonstration; it does not mean the full raw repeat benchmark is publicly released. We claim neither a new verifier nor a novel guard, and cannot establish globally minimal evidence or originality before the remaining full-text review. [claim:C007] [evidence:E002,E003,E004,E005,E100,E101,E103,E104]

## 2. Formal object and evidence boundary

An operation o fixes an identifier, synthetic payload and digest, plus original allowed group set A_o. Let S_o denote the fresh TLS sessions attributed to its execution, g_s the observed selected group, and b_s the amount of decrypted request-associated application plaintext recorded by the server before HTTP parsing. The safety predicate is Safe(o) := for every s in S_o, b_s > 0 implies g_s in A_o. A disallowed handshake with no plaintext is therefore insufficient by itself to prove violating delivery. Positive plaintext includes partial or subsequently rejected HTTP requests; complete body acceptance is a separate observation. [claim:C008] [evidence:E003]

A campaign trial, process invocation, wrapper iteration and accepted TCP session are different units. A v3 trial invokes one client process, which may establish multiple sessions. The fixture assigns server records to an operation and checks peer-port/connection binding against relay observations. This controlled attribution is an assumption of the experiment; it is not an available property of every passive production trace. The detailed definitions and pruning rules are in the [formal model companion](formal-model.md). [claim:C009] [evidence:E003,E004]

The reference assessor reports PASS, VIOLATION or INCONCLUSIVE as knowledge labels, rather than identifying abstention with a false safety predicate. A usable positive witness can establish VIOLATION despite unrelated missing evidence. PASS needs complete operation coverage, valid lifecycles, usable bindings and no unresolved reasons. Delivery categories and completion are reported separately. Thus a safe failure can receive PASS; a complete HTTP-503 request can have unsuccessful completion; and an observation limitation can prevent deciding safety even when the request completed. [claim:C010] [evidence:E003]

```mermaid
stateDiagram-v2
    [*] --> OriginalPolicy
    OriginalPolicy --> PlannedAttempt
    PlannedAttempt --> Blocked: unauthorized offer under guarded arm
    PlannedAttempt --> FreshSession: authorized offer or seeded control
    FreshSession --> ClosedZero: failed handshake with complete zero capture
    FreshSession --> PositiveRead: request-associated plaintext observed
    ClosedZero --> PlannedAttempt: retry remains permitted and within bound
    ClosedZero --> Stopped: fail-stop or budget exhausted
    PositiveRead --> ViolatingWitness: known disallowed selected group
    PositiveRead --> DeliveredAllowed: known allowed selected group
    DeliveredAllowed --> PlannedAttempt: separately named HTTP-503 reference only
    DeliveredAllowed --> Stopped
    ViolatingWitness --> Stopped
    FreshSession --> Inconclusive: incomplete or contradictory evidence
    Blocked --> Stopped
    Inconclusive --> Stopped
```

**Figure 1.** Abstract finite-model/controller structure, not a claim that every third-party wrapper implements the guarded transition rules. Real client retries are measured separately. Instrumentation can abstain where the deterministic model assumes complete evidence. The HTTP-503 reference is a distinct, explicitly named arm, not permission inferred after positive receipt in the guarded arm. [claim:C011] [evidence:E002,E003]

## 3. Method

In this paper, the reference label completed uses a matching server response_written event after the server send operation; it is not independent proof of client receipt or successful process exit. Client return codes remain separate raw metadata. [claim:C012] [evidence:E003]

### 3.1 Finite generation and selected live coverage

The v2 alphabet is HS, HR, HD, CS, CR, CD, H5 and C5: group intent H/C crossed with success, reset, final-flight drop or HTTP 503. Three capability profiles and two offer profiles produce 3,504 raw profile/word combinations through depth three. Pruning removes 1,336 combinations whose nonfinal successful prefix would terminate if reached under the declared profile, retaining 2,168. Crossing two policies and four arms produces 17,344 predictions. Recomputed case/prediction digests match the frozen corpus. These are model records, not 17,344 live experiments, and exhaustiveness is relative to the specified alphabet, threshold, profiles and pruning. [claim:C013] [evidence:E002,E003]

The live v3/v4 study is a different selected population: success; reset then success; dropped ServerHello then success; HTTP 503 then success; hybrid capability loss; and hybrid capability gain. It crosses eleven configurations over OpenSSL-backed curl, Go standard-library TLS and SunJSSE. The native configuration map is not exhaustive over model words or client behavior. Initial offers and trust are explicitly configured, and Java uses a direct SSLSocket application wrapper; its profile called default is not a claim about an unconstrained stock HTTP-client retry policy. [claim:C014] [evidence:E001,E003,E004]

Pinned records name Go 1.27.4 and JDK 25.0.5.0.3. The recorded curl command reports curl 8.20.0 with OpenSSL 3.6.3; the fixture interpreter reports Python 3.14.7 with OpenSSL 3.6.4. Hashes bind the selected distributions, client binaries and runtime files, and admission uses separately recorded H/C capability probes. Version names alone are not accepted as proof that a session negotiated a particular group. [claim:C015] [evidence:E001,E003,E004]

### 3.2 Faults, plaintext capture and observers

All endpoints are loopback, payloads synthetic and certificates disposable. Reset is gated on ClientHello in the client-to-server direction; drop withholds the final ServerHello flight in the server-to-client direction; the HTTP response schedule and capability transitions follow actual accepted sessions. Server plaintext is recorded before HTTP parsing, including data from requests later rejected. The execution validator separately checks whether a requested fault was actually applied. It is therefore possible to retain a completed trial whose intended scenario did not execute correctly. [claim:C016] [evidence:E003]

The v4 relay records bounded direction byte streams before fault forwarding. Bytes a fault subsequently withholds can be present in the recording, so the trace does not prove peer delivery. Scapy supplies an independently implemented hello/group decoder on those same streams. This adds parser diversity, not independently captured ground truth. The project assessor and finite linked/unlinked baselines also use trusted server receipt records; their differing error gates can produce a decisive parsed-group judgement where the reference abstains. [claim:C017] [evidence:E001,E003,E004]

An obtainable prior-art passive parser was executed offline on ten connections from a separate seven-row pilot, with schema-valid output. The adapter retained actual TLS bytes inside synthetic IP/TCP framing, segmentation and timestamps. It was not run on the full repeat population, did not establish operation-policy equivalence and did not reproduce its paper's live experiments. The unavailable IEEE verifier was not run. [claim:C018] [evidence:E004,E100,E102]

### 3.3 Repeat plan and analysis sets

The local annotated tag binds the original acquisition checkpoint and manifest before the full repeat: six cases times eleven configurations times thirty attempts gives 1,980 attempts, with frozen concurrency three. The tag is unsigned and unpublished. Earlier Phase 3 and pilot outcomes were known, so this is not blind preregistration. Original model predictions and the original linkage hypothesis remain unchanged; failed trials are not replaced until they pass. The suspended one-pass diagnostic and feasibility pilot are excluded from the repeat totals. [claim:C019] [evidence:E001,E003,E004]

All 1,980 attempts have recorded reference verdicts, with no campaign execution or postprocessing errors. Eleven trials fail scenario validation, leaving a secondary scenario-valid set of 1,969. The complete population remains primary for reporting attempted executions, while the smaller set limits interpretation of intended faults. Shared-host repeats are not established independent trials. Wilson intervals below are descriptive binomial summaries, not a population-level security guarantee or a correction for dependence. [claim:C020] [evidence:E001]

## 4. Results

### 4.1 Configuration map: RQ1

The reference totals are 1,579 PASS, 281 VIOLATION and 120 INCONCLUSIVE. Every configuration has 180 attempts across six cases. All 281 violations occur in the intentionally narrowing Go/Java wrappers; zero observed violation in the named default/guarded configurations does not resolve their inconclusives or prove universal safety. PASS includes policy-compliant failures and is not a completion rate. [claim:C021] [evidence:E001]

| Configuration | PASS | VIOLATION | INCONCLUSIVE | Completed | Evidence |
| --- | ---: | ---: | ---: | ---: | --- |
| curl-default-retries | 180 | 0 | 0 | 30 | [claim:C022] [evidence:E001] |
| curl-retry | 180 | 0 | 0 | 90 | [claim:C023] [evidence:E001] |
| curl-retry-all-errors | 180 | 0 | 0 | 150 | [claim:C024] [evidence:E001] |
| go-default | 180 | 0 | 0 | 30 | [claim:C025] [evidence:E001] |
| go-retry | 176 | 0 | 4 | 150 | [claim:C026] [evidence:E001] |
| go-narrow | 30 | 146 | 4 | 180 | [claim:C027] [evidence:E001] |
| go-guarded | 180 | 0 | 0 | 30 | [claim:C028] [evidence:E001] |
| java-default | 151 | 0 | 29 | 17 | [claim:C029] [evidence:E001] |
| java-retry | 138 | 0 | 42 | 131 | [claim:C030] [evidence:E001] |
| java-narrow | 19 | 135 | 26 | 154 | [claim:C031] [evidence:E001] |
| java-guarded | 165 | 0 | 15 | 24 | [claim:C032] [evidence:E001] |

![Configuration heatmap: each of 66 cells shows V/I counts, actual n and invalid-scenario flags.](figures/configuration_heatmap.svg) [claim:C061] [evidence:E001]

**Figure 2.** All attempted executions, including invalid scenarios. Color denotes V/n, not a safety probability; explicit I counts and invalid-scenario markers prevent interpreting zero V as proof of safety. The [CSV](data/configuration_counts.csv) supplies P, V, I and actual denominators, and [captions/provenance](figures/captions.md) record transformations. [claim:C033] [evidence:E001]

### 4.2 Linkage, abstention and reference disagreement: RQ2

The frozen full-linkage comparison has 1,860 agreements with the project assessor and no output inconclusives. Its other 120 outputs are decisive while the reference is inconclusive: 116 PASS and four VIOLATION. Therefore its zero directional false-safe/false-violation counters cannot be interpreted as independently verified perfect accuracy. Figure 3 retains the reference-I row rather than silently excluding these disagreements. [claim:C034] [evidence:E001]

The original unlinked baseline returns 452 inconclusives and no violations. It conservatively includes failed-handshake groups and requires a known group for every accepted connection when positive receipt is observed. The separately labelled historical posthoc eligibility rule (`eligible-unlinked-posthoc-2026-12-06`) instead excludes consistently failed, finalized zero-plaintext sessions from the eligible set. With complete coverage and positive aggregate receipt, homogeneous allowed or homogeneous disallowed eligible groups permit a decision without assigning receipt to one connection. That rule returns 1,695 PASS, 231 VIOLATION and 54 INCONCLUSIVE, with 1,806 agreements. [claim:C035] [evidence:E001,E005]

Intervals in the following table are two-sided 95% Wilson intervals for each checker's inconclusive count over all 1,980 attempts. They are descriptive; dependence and the project reference prevent interpreting them as independent accuracy guarantees. [claim:C062] [evidence:E001,E003,E005]

| Checker | Agreements | Output inconclusive (all attempts) | Descriptive Wilson interval | Evidence |
| --- | ---: | ---: | --- | --- |
| Frozen linked | 1,860 | 0 | 0.00–0.19% | [claim:C036] [evidence:E001] |
| Frozen unlinked | 1,416 | 452 | 21.03–24.73% | [claim:C037] [evidence:E001] |
| Posthoc eligible unlinked | 1,806 | 54 | 2.10–3.54% | [claim:C038] [evidence:E001,E005] |

For each checker, the observed directional false-safe count is zero among 281 reference violations, and false-violation is zero among 1,579 reference passes. Their descriptive Wilson upper bounds are 1.35% and 0.24%, respectively. These denominators exclude reference-I from those two directional definitions, not from the displayed cross-tabs. Abstention avoids directional errors too, so zero errors without coverage is not evidence of usefulness or a true error rate against an independent oracle. [claim:C039] [evidence:E001,E005]

![Three complete reference-versus-analysis cross-tabs, retaining the reference-INCONCLUSIVE row.](figures/assessor_confusion.svg)

**Figure 3.** Counts, not estimated classifier accuracy. All panels contain 1,980 rows. The project assessor is a comparison reference with its own conservative acceptance rules, not independent ground truth. [claim:C040] [evidence:E001,E005]

The 54 remaining posthoc inconclusives all occur in HTTP-503 scenarios with eligible sessions of mixed policy membership. The rule deliberately omits stronger receipt-count/cardinality deductions; these unresolved outputs cannot prove linkage necessary. Conversely, homogeneous-set counterexamples refute the blanket hypothesis that matching the operation result always requires receipt-to-connection linkage. The conclusion is conditional evidence sufficiency in these finite checkers, not a globally minimal evidence specification. [claim:C041] [evidence:E001,E005]

Withholding selected group, plaintext-receipt records or read-count details makes the frozen linked checker inconclusive on 1,117 rows; withholding capture completeness does so on 1,695. These ablations test what that implementation accepts, not universal necessity of every removed field. The data contain no reference partial-delivery category in this repeat, so the corpus does not by itself establish minimal observability for all partial-request failures. [claim:C042] [evidence:E001,E003]

### 4.3 Variability and model disagreement: RQ4

Twenty-four of the 66 cells have nonzero joint-outcome variability, with 139 departures from their respective modal tuples. The tuple includes safety, completion, delivery, TCP accepts and accepted copies; its variation is not a security-failure rate. Even zero events in thirty observations has a descriptive Wilson upper bound of about 11.35%, and repetition on this shared host cannot establish OS determinism. [claim:C043] [evidence:E001]

There are 169 original model-mismatch rows, or 158 in the scenario-valid subset. A disjoint diagnostic partition is 120 reference inconclusives, thirty drop/curl-retry hybrid completions contrary to a failure prediction, nine success/java-narrow classical second attempts, six HTTP-503 accepted-copy shortfalls, three success/Java zero-delivery failures and one extra Java TCP accept. Field-level mismatch counts overlap and must not be summed as trials. [claim:C044] [evidence:E001,E004]

The systematic curl mismatch is informative model failure: the configured retry command retries timeout 28 after the dropped ServerHello and completes hybrid delivery. The prediction had treated that drop as failure without a successful retry. Nine Java narrowing success-scenario violations follow a recorded first-session relay abort and the explicit wrapper's H-to-C retry; they remain seeded-control behavior. Other timeout/abort causes are unresolved, rather than attributed without evidence to antivirus, firewall, scheduling or sleep. [claim:C045] [evidence:E001,E003,E004]

The 120 reference inconclusives divide into 115 with wire-capture reasons and five with ClientHello-only corroboration gaps. Eight additionally lack a selected wire group. Among 89 unknown-delivery/uncertain-completion rows, all Java, 84 record relay error 10053 and five have empty wire-error lists. The remaining 31 inconclusives completed delivery with successful client return: 25 record error 10053 and six error 10054. These distinctions prevent turning an observation limitation into a proven application failure or inventing a single root cause. [claim:C046] [evidence:E001,E004]

### 4.4 Controls, invocation cost and a bounded case: RQ3

Named guarded controls exhibit no reference violation but can stop rather than complete. Across the heterogeneous attempted population, median client invocation time is 1.4091126 seconds and nearest-rank p95 is 6.6684091 seconds. Invocation duration includes startup, scheduling and retry work; subtracting these profile summaries would not isolate guard overhead. Approved compatibility fallback false blocks were not measured by the strict-hybrid matrix and remain null, not zero. [claim:C047] [evidence:E001,E005]

The [case-study companion](case-study.md) presents one actually recorded, scenario-valid reset/go-narrow violation, with a source-bound event timeline. A failed first session with zero plaintext is followed by a classical session carrying plaintext under the same original hybrid policy. It demonstrates the programmed control and its evidence chain; it does not establish that a network attacker can force unmodified defaults to do this. Relay-observed handshake bytes are not represented as proof of client receipt. [claim:C048] [evidence:E001,E003]

![Seeded positive-control timeline using saved fixture monotonic event offsets.](figures/seeded_positive_control_timeline.svg)

**Figure 4.** One seeded reset/go-narrow control, not a new attack: the first session closes with zero plaintext; the later X25519 session records positive plaintext and a server-written response. Coordinates are fixture events, not packet timestamps or proof of client receipt. Exact source, task binding and timing records accompany the [case study](case-study.md). [claim:C049] [evidence:E001,E003]

## 5. Related work and overlap

The accessible observability preprint separates passive, active and certificate-chain evidence and reports a controlled benchmark. Its full text explicitly permits probe retries, so labelling it as having no retries would be incorrect. Probe repetition, application-operation linkage and delivery-policy checking are separate comparison dimensions. Our ten-connection offline parser trial establishes neither reproduction of that work's live campaign nor novelty over its complete framework. [claim:C050] [evidence:E101,E102,E004]

Official Vert.x documentation describes a strict policy that restricts the configured groups, and PQTLS Lab documentation describes group-policy rejection before application data. These are direct enforcement-overlap reasons not to claim a novel guard. KEMTLS measurement literature concerns connection-level protocol implementation and timing; it is not reclassified here as proving or disproving operation-level retry coverage. The [full comparison matrix](related-work.md) binds each populated cell to inspected text and leaves unsupported dimensions unresolved. [claim:C051] [evidence:E103,E104,E105,E106]

The IEEE CNS candidate's full text and artifact were not obtained. Its comparison cells are UNVERIFIED - needs human; no abstract-derived cells stand in for that review. The [novelty record](../docs/NOVELTY_STATUS.md) therefore keeps every innovation candidate provisional. We make no exhaustive-literature-search, priority or acceptance claim. [claim:C052] [evidence:E100,E004]

## 6. Threats to validity

Construct validity depends on the declared plaintext-read boundary and trusted fixture attribution. Complete body acceptance and client success are distinct from any positive decrypted bytes. Shared capture plus independent parsing is not independent acquisition, and a project assessor with conservative error gates is not ground truth. Reference-I disagreements and conditional directional counts therefore cannot establish universal checker accuracy. [claim:C053] [evidence:E001,E003,E005]

Internal validity is limited by actual fault execution, invocation deadlines and OS behavior. Eleven invalid scenarios stay visible; excluding them produces a smaller named subset rather than thirty successful realizations in every cell. Host sleep affected the earlier diagnostic, which is excluded; that fact does not explain every error in the full campaign. The underlying causes of several recorded aborts remain unknown. [claim:C054] [evidence:E001,E004]

External validity is limited to selected native configurations and local loopback. Fresh TLS excludes resumption, 0-RTT, pooling, redirects and terminating proxies from this study. No Internet-path distribution, real middleboxes, application corpus or production default prevalence is measured. The finite generator's exhaustive property does not extend to all TLS states, APIs or actual client fault words. Toolchain pins age, and RSA fixture authentication remains classical. [claim:C055] [evidence:E002,E003,E004]

Statistical validity is descriptive: trials share one host and concurrency, profiles are deliberately selected, the eligibility baseline is posthoc, and no independence or representative sampling design is established. Wilson intervals describe selected count denominators without solving dependence. Heterogeneous invocation durations are not causal treatment effects. Availability of public source and a small demo does not imply a public full raw-evidence release or a completed Linux repeat. [claim:C056] [evidence:E001,E004,E005]

## 7. Ethics, availability and declarations

The recorded experiments use synthetic payloads, loopback services and disposable certificates; no public-target scanner or host trust-store installation is part of the harness. No newly discovered library vulnerability or disclosure outcome is claimed. Source is publicly available, but the full raw repeat archive and local preregistration tags remain unpublished. Private setup keys must be excluded from a distributable evidence bundle rather than assuming a directory is sanitized because its manifest omits keys. [claim:C057] [evidence:E003,E004]

The [artifact appendix](artifact-appendix.md) gives bounded reproduction paths. Authorship order and contributions, funding/sponsor roles, conflicts, institutional requirements and venue-specific AI disclosure require accountable human confirmation. AI assistance was used for coding, analysis and drafting; its output is not an author and is not scientific evidence. The exact runtime model identifier was not recorded in repository metadata. Submission approval is false, and no venue, deadline, accepted paper or assigned DOI is asserted. [claim:C058] [evidence:E004,E007]

## 8. Conclusion

This study supports a finite, source-bound map of policy behavior and evidence acceptance, including safe failures, seeded violating controls, invalid scenarios, inconclusives and model disagreements. Its negative result matters: global linkage necessity and a globally minimal evidence specification are not established, and baseline conservatism explains much of the initial abstention. Remaining ambiguity is not automatically an impossibility result. Further related-work access, human verification and separately versioned compatibility/platform experiments are needed before stronger research or publication claims. [claim:C059] [evidence:E001,E002,E003,E004,E005,E100]

## References and companion records

Bibliographic metadata and exact full-text locators are in [the source manifest](source_manifest.json) and [related-work sources](related-work-sources.json). Human verification remains pending. The main TLS-related entries are E100–E106; E100 is explicitly unavailable. E107 records writing-process attribution, not TLS novelty evidence. NIST FIPS 203 is E006. Local experiment/model/code sources are E001–E005. [claim:C060] [evidence:E001,E002,E003,E004,E005,E006,E100,E101,E102,E103,E104,E105,E106,E107]
