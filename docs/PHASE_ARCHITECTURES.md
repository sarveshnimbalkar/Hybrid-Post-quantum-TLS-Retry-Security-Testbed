# System architecture of every phase

This guide follows the original improvement plan's **Phases 0–7**. These are
different from the older `P1`–`P4` component/milestone labels in the working-model
README. A phase is a stage of the research project, not another deployed service.
Phases build on the same synthetic loopback testbed. Retained verification records
describe their identified source snapshots; they do not certify later local repairs.

The diagrams distinguish existing source from proposed work. Current status comes
from the linked source and retained phase records; this documentation change did
not rerun TLS experiments or verify the latest remote CI status. Future boxes are
responsibilities to implement, not claims that new modules already exist.

| Phase | Purpose | Status supported by this checkout |
| --- | --- | --- |
| 0 | Establish the baseline and preserve failures | Historical baseline and subsequent rechecks recorded; complete source-read coverage remains limited |
| 1 | Make the existing experiment reproducible | Runner implemented; an identified earlier Linux/Docker/CI run and sample are recorded |
| 2 | Extend the finite model and live controls | Local implementation and native Windows/Kali verification recorded; v2 Docker/CI acceptance pending |
| 3 | Measure real client retry configurations | Multi-stack v3 path and 66-row measurement completed locally; one prediction mismatch preserved |
| 4 | Compare independent observers and establish rigor | Local Scapy observer, comparison, mutation and repeat driver implemented; full tagged N=30 campaign completed with unresolved measurement/validation limitations |
| 5 | Consolidate engineering and documentation | Implemented locally: archive/contrib separation, metadata, quality gates and gradual typing; new CI/container verification pending |
| 6 | Produce the evidence-backed paper | Proposed and conditional on experiments and human full-text review |
| 7 | Package the benchmark and practitioner outputs | Proposed; no upstream or publication outcome is claimed |

## Phase 0 — baseline and safety net

**Architecture:** inspect the existing system and run its tests before changing
it. The test runner exercises operation/policy binding, the controller, curl,
the local fault relay/server and evidence assessors. Logs and environment records
flow into the baseline report; failures remain evidence for portability repairs.
This phase adds an audit trail around the original system rather than a new TLS
path. [Baseline](BASELINE.md), [source coverage](PHASE0_SOURCE_COVERAGE.md) and
[resolution/rechecks](PHASE0_RESOLUTION.md) explain the historical scope.

```mermaid
flowchart TB
    accTitle: Phase zero baseline architecture
    accDescr: Source inspection and existing tests produce preserved environment records and failures, which inform the baseline and repair list.
    source["Existing source and tests"] --> inspect["Source and documentation inspection"]
    source --> tests["Existing test suites"]
    tests --> system["Controller, curl, relay, local TLS server and assessors"]
    system --> records["Actual logs, environment and failures"]
    inspect --> baseline["Baseline report and unresolved gaps"]
    records --> baseline
    baseline --> repairs["Inputs to reproducibility repairs"]
```

The original 127-versus-97 count conflict is resolved in the historical baseline;
that historical count is not the current suite size. Baseline failures and later
successful runs refer to different source/environment snapshots.

## Phase 1 — reproducibility

**Architecture:** Make and Compose start one isolated container containing the
whole loopback experiment. The Dockerfile builds pinned Python, OpenSSL and curl
sources; runtime toolchain discovery checks the actual backend. Within that
container, `evaluate_v1.py` enumerates scenarios and freezes predictions before
the controller executes them. Client results, relay observations and server
plaintext reads become evidence, assessments and reports. CI calls the public
commands and strict gates; an exported sample makes one recorded run inspectable.
These are components within one runner, not separately networked containers.

```mermaid
flowchart TB
    accTitle: Phase one reproducible runner architecture
    accDescr: Make or CI launches an isolated pinned container. Frozen predictions and live loopback evidence meet only at the comparison and reporting stage.
    entry["Make commands or GitHub Actions"] --> container["Dockerfile and compose.yaml: isolated runner"]
    container --> evaluator["evaluate_v1.py: enumerate and freeze predictions"]
    evaluator --> controller["controller.py and fixtures_v1.py"]
    controller --> live["client.py: curl to fault_proxy.py to tls_server.py"]
    live --> evidence["Client, wire and pre-parser plaintext evidence"]
    evidence --> assess["evidence_v1.py and report_v1.py assessments"]
    assess --> comparison["Model comparison, JSON and HTML reports"]
    evaluator -->|"frozen predictions"| comparison
    comparison --> gate["scripts/check_suite.py and preserved sample"]
```

The two v1 assessments share helpers and witness assumptions; they are not
independent observers. Runtime provenance records versions, hashes and supplied
image identity, with attribution limits. See [Phase 1 status](PHASE1_STATUS.md),
[reproduction](REPRODUCIBILITY.md), [isolation](FIREWALL.md),
[toolchain source](../pqc_model/toolchain.py) and the
[recorded container sample](../examples/phase1-container/README.md).

## Phase 2 — model extension

**Architecture:** a pure prediction path and a live execution path receive the
same selected case, policy and arm. `generator_v2.py` supplies bounded token
sequences, capability profiles and ordered-offer profiles. `model_v2.py` predicts
them without importing the runtime. `evaluate_v2.py` writes and hashes the selected
manifest before calling `runtime_v2.py`. The runtime reuses the established curl,
fixture and receipt boundary while adding capability transitions, real HTTP 503
responses and the HRR-aware relay. Predictions never feed the assessor.

```mermaid
flowchart TB
    accTitle: Phase two model and execution architecture
    accDescr: A common case feeds independent prediction and live execution paths. Evidence alone feeds assessment, and frozen predictions are compared afterwards.
    cases["generator_v2.py: tokens, capability and offer profiles"] --> model["model_v2.py: pure predictions"]
    model --> manifest["evaluate_v2.py: freeze and hash manifest"]
    manifest --> runtime["runtime_v2.py: run selected case, policy and arm"]
    runtime --> live["curl, V2Relay and Phase2TLSServer"]
    live --> evidence["ClientHello and HRR observations, receipts and journals"]
    evidence --> assessor["evidence_v2.py: observed verdict"]
    assessor --> compare["evaluate_v2.py: compare predictions and observations"]
    manifest -->|"expected values only here"| compare
    compare --> report["Summary, results and report_v1.py HTML"]
```

H/C mean `X25519MLKEM768`/`X25519`. Eight tokens combine those groups with
success, ClientHello reset, final ServerHello-flight drop or HTTP 503. Capability
profiles are stable-both, hybrid-off and hybrid-on; transitions count accepted TCP
connections, including failed handshakes. HRR is a legitimate path within one
connection, represented through ordered group offers and observed ClientHellos.
Plaintext is counted before HTTP parsing, so partial receipt survives a failed
request or response.

Four implemented arms are `guarded-v2`, `seeded-unguarded-v2`, `fail-stop-v2`
and `http503-reference-v2`. The seeded arm deliberately bypasses group membership
as a positive control. The separate 503 reference can retry after verified
receipt and expose duplicate delivery; ordinary guarded execution stops there.
Safety, completion and delivery are separate outputs.

The [v2 model guide](model/README_V2.md) defines pruning, bounds and frozen
[cases](../pqc_model/testdata/v2/cases.json)/
[prediction digest manifest](../pqc_model/testdata/v2/expected.json).
[Phase 2 status](PHASE2_STATUS.md) records native verification and the limited
smoke scope: the full bounded population has not been run live. The implementation
does not provide independent observer comparison; summaries say
`not_performed_v2`. `make demo-v2` selects the v2 smoke;
`make demo` and `make campaign` still select the v1 evaluator.

## Phase 3 — real client arms

**Implemented architecture:** the v3 evaluator drives three curl configurations,
four Go configurations and four direct SunJSSE configurations. The selected
six-case corpus covers success, reset, drop, HTTP 503, capability loss and gain.
The planned matrix therefore has 66 executions; it is selected coverage, not
bounded-exhaustive TLS verification. Go and Java retry/narrow/guard decisions
are explicitly named project wrappers. Java uses direct TLS sockets rather than
the stock Java HTTP client's retry behavior.

```mermaid
flowchart TB
    accTitle: Phase three modular client architecture
    accDescr: Bound capability probes admit named client runtimes before frozen predictions enter local Git history. Separate matched client executions produce wire and receipt evidence for evidence-only assessment and subsequent prediction comparison.
    build["build_phase3.py: checked toolchains and eleven-profile registry"] --> probes["evaluate_v3.py: H-only and C-only bound probes"]
    probes --> freeze["Freeze predictions, source/runtime hashes and operation bindings"]
    freeze --> git["Exact manifest in local Git history"]
    git --> runtime["runtime_v3.py: one invocation, multiple TCP sessions"]
    runtime --> clients["curl/OpenSSL, Go crypto/tls, direct Java SunJSSE"]
    clients --> fixtures["SequenceRelay and SequenceServer: event-triggered faults and capability changes"]
    fixtures --> evidence["Per-session wire observations and pre-parser receipt journals"]
    evidence --> assessor["evidence_v3.py: correlate and classify observed evidence"]
    assessor --> compare["evaluate_v3.py: measured matrix and mismatches"]
    freeze -->|"predictions only at comparison"| compare
```

The runner preserves raw invocation output and every observed connection rather
than treating a wrapper iteration as a TCP attempt. The assessor correlates server
peer ports with relay upstream ports, keeps safety/completion/delivery separate,
and requires complete evidence for PASS. Configured groups alone never prove
negotiation. Admission binds successful H/C wire and receipt probes to actual
runtimes; the Java client API leaves its negotiated-group field null.

All campaign profiles start with an explicit hybrid-only offer. Curl's default
retry profile preserves its retry setting but constrains TLS/groups/trust, so it
is not an unconstrained stock-default experiment. The `narrow` wrappers remain
labelled positive controls and the `guarded` wrappers are policy-preserving
controls. Separate executions use matched scenarios and request bytes, not one
shared TLS session. Independent observer comparison is not performed in v3.

[Phase 3 status](PHASE3_STATUS.md), [Go](PHASE3_GO.md), [Java](PHASE3_JAVA.md),
[evidence](PHASE3_EVIDENCE.md), [runtime](../pqc_model/runtime_v3.py) and
[evaluator](../pqc_model/evaluate_v3.py) describe the implemented boundaries.
The local bootstrap is pinned for Windows x64. Bound H/C capability probes and
a preregistered six-case � eleven-configuration measurement completed across
three TLS families. See the [results](PHASE3_RESULTS.md): one curl availability/
connection-count prediction mismatch remains, so strict zero-mismatch acceptance
is false. Deliberately narrowing wrappers account for the observed violations.
`execution_v3.py` checks fault/capability execution separately from safety.
Linux/container v3 acceptance remains open; Phase 4 local implementation and measurement status follow below.

## Phase 4 — independent observers and rigor

**Implemented locally; full repeat campaign recorded.** Each execution retains
one set of relay TLS bytes, fixture receipts and connection identifiers. Scapy
2.6.1 independently decodes hello fields from those same streams. This is parser
independence, not an independent network recording or proof of peer delivery.
The linked and unlinked finite classifiers compare against the project assessor;
its labels are a reference, not asserted independent ground truth.

```mermaid
flowchart TB
    accTitle: Implemented phase four measurement and analysis architecture
    accDescr: A local annotated preregistration tag binds the matrix and hashes. Loopback executions produce bounded relay streams and receipts. Independent decoding, finite comparisons, statistical analysis and separate posthoc checks consume retained evidence.
    tag["Local annotated tag: manifest and source/runtime hashes"] --> driver["Repeat driver: 6 cases × 11 configurations × 30 attempts"]
    driver --> fixture["Synthetic loopback TLS fixture and bounded fault relay"]
    fixture --> raw["Durable raw streams, receipts, execution and fault records"]
    raw --> reference["Project operation assessor: reference labels"]
    raw --> scapy["Pinned Scapy hello/HRR/group decoder"]
    scapy --> comparisons["Linked/unlinked comparisons and field ablations"]
    reference --> comparisons
    raw --> external["Original passive parser on derived synthetic pcap framing"]
    comparisons --> report["Actual denominators, variability, Wilson intervals and mismatches"]
    external --> report
    raw --> posthoc["Separately dated posthoc eligibility baseline"]
    mutants["Three real classifier source mutants and offline tests"] --> report
```

The seven-row pilot and 66-attempt suspended diagnostic remain separate from the
completed 1,980-attempt campaign (11 invalid scenarios, 169 model-mismatch rows).
See [measured results](PHASE4_RESULTS.md) for actual counts and limitations. The tag is local and unsigned; source publication excludes raw evidence and
preregistration tags. Automatic idle sleep is temporarily prevented during the driver, without
changing firewall, display, lock or persistent power settings.

The accessible arXiv analyzer actually processed ten pilot connections offline.
Its pcap headers, segmentation and timestamps were synthesized around exact TLS
bytes; this is not reproduction of its paper's live experiments. The IEEE
verifier remains unavailable. The original unlinked checker is conservative;
a separately dated posthoc pilot analysis records that limitation without
rewriting frozen predictions or outputs. Ablations measure these finite checkers,
not globally minimal evidence or universal necessity of request linkage.

See [status](PHASE4_STATUS.md), [observer boundaries](PHASE4_OBSERVER.md),
[statistics and mutation](PHASE4_RIGOR.md), [prior art](PHASE4_PRIOR_ART.md) and
[posthoc methodology](PHASE4_METHOD_LIMITS.md). Compatibility fallback false-block
counts remain unmeasured by the strict-hybrid matrix. Phase 4 container execution
and remote CI have not been verified. Seeded narrowing wrappers are controls,
not discovered client vulnerabilities.

## Phase 5 — engineering quality

**Implemented locally, with external verification pending.** The research core
owns its active observer. Archived pilots retain their own tests and frozen-child
isolation; peripheral consent has a contrib implementation and compatibility shim.
Runtime provenance includes the actual implementation. Frozen historical evidence
and preregistration records were not rewritten by relocation or formatting.

```mermaid
flowchart TB
    accTitle: Implemented phase five engineering architecture
    accDescr: Active research code is separated from archived pilots and peripheral consent. Strict tests and scoped quality checks support documented development, while remote CI and releases remain separate gates.
    repo["Research repository"] --> core["pqc_model: active model, observer, runtime and evidence"]
    repo --> archive["archive/topic-selection: pilots + strict legacy tests"]
    repo --> contrib["contrib/recovery: consent implementation + compatibility shim"]
    core --> provenance["Runtime hashes include actual contrib code"]
    core --> checks["Core + archived + posthoc strict suites"]
    repo --> quality["Ruff over active code; strict mypy over three boundary modules"]
    repo --> docs["MIT, citation, contribution, security, scenarios and limits"]
    checks --> ci["Configured CI; new remote run pending"]
    quality --> ci
    docs --> release["Future reviewed release or paper artifact; not yet published"]
```

See [Phase 5 status](PHASE5_STATUS.md), [checklist](PHASE5_CHECKLIST.md),
[scenario guide](HOWTO_ADD_SCENARIO.md), [limitations](../limitations.md),
[archive](../archive/topic-selection/README.md) and
[contrib](../contrib/recovery/README.md). Typing is explicitly gradual rather
than a claim of whole-project static verification. Older phase test counts and
hashes remain tied to their original snapshots. Source publication was authorized
after the final Phase 5 bug audit; raw evidence and release tags remain separate.

## Phase 6 — paper

**Implemented local draft, human review pending:** the paper consumes frozen
artifacts through hash-checked offline reporting utilities. Formal definitions,
selected live results, observer comparisons and mismatch records feed a draft
with exact claim bindings. Machine checks do not establish scientific truth.
Related-work cells require full-text evidence; unavailable IEEE material and
human source verification remain gates. Novelty remains provisional.

```mermaid
flowchart TB
    accTitle: Local phase six paper evidence architecture
    accDescr: Frozen artifacts feed hash-checked offline displays and a draft with claim bindings. Human verification and declarations remain open before any submission.
    formal["Formal property and bounded scenario definitions"] --> draft["Short-paper draft and artifact appendix"]
    results["Frozen client evidence, cost and mismatch artifacts"] --> offline["Hash-checked offline CSVs, displays and provenance"]
    offline --> draft
    texts["Full-text related-work evidence"] --> overlap["Overlap table and provisional novelty assessment"]
    human["Human review of unavailable full text and artifacts"] --> overlap
    overlap --> draft
    draft --> claims["Claim-to-evidence review, limitations and negative results"]
    claims --> figures["Data-backed figures, ethics and artifact references"]
    figures --> gate["Human source verification, declarations and venue review: OPEN"]
```

RQ2 is the planned headline, RQ1/RQ4 support it, and RQ3 is a short control section.
The formal rule, bounded generator, measured cross-stack map, evidence analysis
and reusable benchmark are conditional contributions. The guard, a seeded bypass
and a new vulnerability are not automatically contributions. Unavailable full-text
cells must remain `UNVERIFIED - needs human`; producing a draft does not establish
novelty, acceptance or publication. See the [paper guide](../paper/README.md),
[Phase 6 status](PHASE6_STATUS.md) and [research gates](GATE_TODO.md).

## Phase 7 — impact

**Proposed architecture:** package only demonstrated scenarios, expected outcomes
and policy-preserving behavior. Convert measured lessons into practitioner guidance,
and prepare archive metadata for a reproducible release. Prepare an upstream issue
or disclosure draft only when actual evidence supports a real library issue;
human disclosure and submission gates precede sending or publishing it.

```mermaid
flowchart TB
    accTitle: Proposed phase seven impact architecture
    accDescr: Validated experiments feed a benchmark library, practitioner guidance and archive metadata. A real supported issue can feed a disclosure draft subject to human action.
    evidence["Validated experiments and documented limits"] --> library["Documented cases, expected verdicts and policy layer package"]
    evidence --> guidance["Experiment-grounded practitioner checklist"]
    library --> archive["DOI-ready archive metadata and release bundle"]
    evidence --> issue{"Real supported library issue?"}
    issue -->|"Yes"| draft["Minimal reproduction and disclosure or upstream draft"]
    draft --> human["Human disclosure and submission gate"]
```

Archive metadata is not an assigned DOI, and a draft is not a sent disclosure or
an accepted upstream change. Human gates also include venue/deadline decisions.
No Phase 7 outcome is established by the current loopback controls.

## Boundaries carried across all phases

All live tests use disposable test certificates, synthetic requests and loopback
endpoints. No test trust enters the OS store. Original policy remains bound to the
operation; missing evidence is an observation limitation, never permission to
weaken policy. Expected labels and predictions are comparison inputs only.
Bounded enumeration covers a declared model and depth, not all TLS behavior.
The [current architecture](ARCHITECTURE.md) and linked phase status records remain
the implementation references; Phase 3 describes locally measured configurations with a preserved prediction mismatch;
Phase 4 distinguishes implemented components from pending measurements; Phase 5 records local engineering work; Phase 6 records a local paper draft with human gates; Phase 7 remains proposed.
