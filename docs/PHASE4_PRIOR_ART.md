# Phase 4 prior-art feasibility

Review date: 2026-12-06. Scope: primary-source discovery and static artifact
inspection, followed by the bounded offline extraction trial recorded below.
The original reference passive parser was executed on derived inputs; no paper
benchmark reproduction or project policy scoring is claimed. This report supports
the proposed observer comparison in
`PHASE_ARCHITECTURES.md`; it does not close the replication gate in
`../../topic-selection/replication-extension-plan.md`.

## Access checks

| Candidate / exact URL | Observed access in this review | Consequence |
| --- | --- | --- |
| [arXiv record](https://arxiv.org/abs/2605.02978) | Primary record accessible | Identifies the observability preprint; not evidence of peer review |
| [arXiv full HTML v1](https://arxiv.org/html/2605.02978v1) | Full HTML accessible; targeted inspection | Full-text comparison is possible; this pass is not an exhaustive novelty review |
| [Public artifact](https://github.com/hypergalois/pqc-tls-observability) | GitHub repository page accessible | Source obtainable publicly; existing local reference inspected read-only |
| [IEEE abstract](https://ieeexplore.ieee.org/abstract/document/11720907) | Publisher-origin indexed abstract returned by search; direct open inaccessible through browsing tool | Abstract-level claims only |
| [IEEE document](https://ieeexplore.ieee.org/document/11720907) | Direct open inaccessible through browsing tool | Full text not obtained |
| [IEEE PDF endpoint](https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber=11720907) | Direct open inaccessible through browsing tool | No PDF inspected |
| [DOI resolver](https://doi.org/10.1109/CNS69863.2026.11720907) | Direct open inaccessible through browsing tool | Does not establish that no accessible copy exists |

Searches used the exact observability title, exact IEEE title, `Negoguard TLS`,
`"Negoguard" github`, the exact IEEE title with `pdf`,
`site:arxiv.org "When Hybrid TLS"`, and `site:github.com "Aydeger" "TLS"`.
No verified Negoguard artifact or full-text URL was established by these searches.
Unrelated search results were not treated as evidence. Access failures above are
tool observations, not verified HTTP status codes, paywall diagnoses, or proof of
nonavailability.

## Observability artifact: feasible, with a nontrivial input boundary

The primary [artifact README](https://github.com/hypergalois/pqc-tls-observability)
describes separated passive/active/chain/registry evidence and frozen offline
verification. The paper and its reported benchmark counts remain author-reported
results. Their availability is not a live reproduction of those results here.

Static inspection used the existing local checkout
`../../topic-selection/pqc-tls-observability-reference`, whose observed Git HEAD
was `34c8125e01860c738c0c095304d6dbb1f4a37349`. The local checkout was not refreshed;
its exact identity with today's remote HEAD is unverified. Files inspected:
`README.md`, `parsers/passive/observe_pcap.py`,
`schema/observation.schema.json`, `rules/generate_results.py`,
`rules/engine.py` (input loading), and `scripts/verify_repository.sh`.

Verified code-level input requirements:

- `observe_pcap.py` accepts a positional scenario-run manifest, optional output
  JSONL path and run ID. It resolves `scenario_path` and `artifacts.pcap` beneath
  its artifact root and reads scenario target port/client-profile metadata.
- Its reader checks classic little-endian microsecond pcap magic. It strips a
  four-byte loopback header for link type 0, otherwise interprets the packet as
  IP. Therefore arbitrary Ethernet pcaps or pcapng are not established compatible
  by this implementation, even though the observation schema lists pcapng among
  possible source-artifact types. Capture conversion requires validation.
- Passive stream selection groups packets by target port, rather than a complete
  TCP connection tuple. A multi-connection retry operation cannot safely be passed
  as one pcap to this path: isolate each TCP connection first and retain a separate
  operation-to-connection mapping. Test overlapping connections explicitly.
- Observation JSON requires identity, timestamp, evidence surface, parser and
  registry versions, raw/canonical fields, completeness/ambiguity and provenance;
  source-artifact metadata includes a SHA-256 and capture times. Project
  `operation-evidence/v3` JSON is not this schema.
- `generate_results.py` reads an index with passive, active and chain observation
  paths. Its three modes are `passive_only`, `passive_active`, `multi_surface`.
  The input loader accesses active and chain files in the corresponding modes;
  absent observations must not be fabricated to satisfy those modes. A passive
  comparison can use the inspected lower-level engine entry point after a pinned
  adapter and schema validation are reviewed.
- The local README's quick-start names `scripts/verify_artifact.sh`, which is
  absent in this checkout. `scripts/verify_repository.sh` exists and invokes four
  offline verification programs. This discrepancy must be resolved against a
  pinned upstream version before documenting an executable reproduction command.

Current `runtime_v3.py` writes derived relay observations in `evidence.json`,
client output and receipt journals; its inspected output-writing block does not
provide the packet-capture input above. Feeding selected groups derived by this
project into the prior-art observation schema would compare downstream inference
on shared extracted fields, not independent wire extraction. The Phase 4 adapter
must instead preserve independently recorded packets and provenance, normalize
validated capture framing, split sessions, invoke the original passive parser,
and compare selected-group/HRR/uncertainty outputs per connection. Keep receipt
and operation linkage external and label any operation-level aggregation as a
project extension. Do not present native measurement planes as equivalent to this
project's safety/completion/delivery verdict without a documented mapping.

Feasibility conclusion: source and an inspectable parser are available, and the
bounded trial below establishes passive-parser execution on derived per-connection
inputs. Adapted policy scoring and operation-level equivalence remain unverified.

## Executed offline extraction trial

After inspecting the full original `observe_pcap.py`, its imported `common.py`,
registry-loading paths and CLI, the adapter `pqc_model/prior_art_v4.py` invoked
the original parser as a subprocess. The reviewed entry point reads local files,
loads local YAML registries and emits JSON. Certificate helpers include local
OpenSSL subprocess calls; these TLS 1.3 streams do not expose plaintext
Certificate messages. No live scanner, artifact verification shell script,
network probe, installation, packet driver or firewall change was used.

Commands actually executed from the project checkout:

```powershell
python -m unittest pqc_model.test_prior_art_v4 -v
python -m pqc_model.prior_art_v4 --reference ../topic-selection/pqc-tls-observability-reference --input-root artifacts/phase4-pilot-final --output artifacts/phase4-prior-art-pilot
```

All four adapter tests passed: exact byte preservation across multiple synthetic
packets, absent server stream preservation, corrupted payload rejection and
truncated pcap rejection. The original upstream parser returned exit code 0 for
**10 connections from seven pilot executions**, and all 10 outputs passed its
observation JSON schema, including format checks. These counts describe this
extraction trial only; they do not validate a paper benchmark or a safety verdict.

Actual inputs were `wire_trace.client_b64` and `wire_trace.server_b64` in the
frozen pilot evidence. The adapter rejects trace errors/wrong capture boundaries.
Each input connection becomes its own classic raw-IP pcap and manifest. Both
directional TLS byte streams roundtrip exactly through an independently written
pcap decoder, with stream hashes and checksums verified before invoking upstream.
No selected-group or model-prediction field constructs these inputs.

**The pcap is derived, not an original packet capture.** IP/TCP headers, sequence
numbers, packetization, timestamps and cross-direction ordering are synthetic.
The raw relay streams preserve bytes within each direction but do not preserve
network segment boundaries or cross-direction timing. This trial therefore tests
TLS byte extraction only. Upstream fragmentation/timestamp/completeness outputs
must not be interpreted as measurements of real packets or authenticated handshake
completion. Specifically, inspected upstream `handshake_complete` tests for
ClientHello/ServerHello presence (and two hello legs for HRR), not Finished
verification. Its fixed source-note wording about laboratory loopback pcaps is
retained verbatim in raw output; the adapter report provides the actual derived
input provenance and supersedes any inference of original packet capture.

Ignored local outputs are under `artifacts/phase4-prior-art-pilot/`: `report.json`
records the reference Git commit, parser/common/schema/registry SHA-256 values,
Python/dependency versions, source evidence hashes, lossless stream hashes,
actual commands, exit codes and stdout/stderr hashes. Each connection folder
retains derived pcap, scenario, manifest, raw stdout/stderr, schema-validated
observation and adapter status. Reference Git status was clean after execution.
Parser version in the outputs is `passive-parser-0.8.0`; reference commit remains
`34c8125e01860c738c0c095304d6dbb1f4a37349`. Repeated extraction may change upstream
`provenance.created_at`; input hashes and raw output hashes are separately recorded.

This trial closes the narrow 'can the accessible original passive parser process
these losslessly encapsulated bytes?' question. It does not close authentic
packet-capture comparability, operation linkage, prior-art policy inference,
Negoguard availability or full-paper reproduction.

## Fixture runtime pinning for the Phase 4 freeze

`pqc_model/fixture_pin_v4.py` exposes `server_runtime()` for the preregistration
manifest and `fixture_fingerprints()` for subsequent full-map equality checks.
The record binds the current interpreter image, actual imported `ssl.py`,
`_ssl` binary, `socket.py`, `_socket` binary and exact `runtime_v3.OPENSSL`
selection. On Windows it inventories every immediate colocated `.dll` and `.pyd`
in the interpreter-image, selected OpenSSL and `_ssl` parent directories. Discovery
is repeated so a library addition/deletion changes the mapping, not merely a
library's changed content. Missing required files fail closed. Version records
include `sys.version`, Python's `ssl.OPENSSL_VERSION` and the selected executable's
actual `openssl version -a` output.

On this host `sys.executable` is a Microsoft Store App Execution Alias that fails
strict file resolution with WinError 1920. The implementation records that literal
alias and uses Windows `GetModuleFileNameW(NULL)` to identify and hash the actual
loaded interpreter image; it does not select another Python from PATH. The
observed image was the installed Python 3.11 `python3.11.exe`. A smoke invocation
successfully hashed 117 files; Python SSL reported OpenSSL 3.0.13, while the exact
selected fixture certificate-tool executable reported OpenSSL 3.6.4. These are
separate runtimes, both recorded rather than conflated.

Four fixture-pin tests passed after an initial expected missing-module test
failure: colocated DLL content change/deletion, missing required module, inclusion
of immediate PYD while excluding unrelated/nested files, and explicit non-Windows
scan scope. These tests use temporary filesystem fixtures. This bounded inventory
is not full process attestation: transitive OS/PATH/provider dependencies outside
the scanned directories and Linux shared-library resolution remain unknown.
The parent runner must store `server_runtime` before freezing and compare the
complete current fingerprint mapping before accepting resumed/new rows.

## IEEE CNS candidate: Negoguard remains an unresolved gate

The [publisher abstract](https://ieeexplore.ieee.org/abstract/document/11720907)
identifies *When Hybrid TLS Is Not Enough: Parser Robustness, API Exposure, and
Policy Drift in Post-Quantum TLS 1.3* and its prototype **Negoguard**. It reports
evaluation using synthetic cases and captured hybrid/split-termination traffic.
That makes the work directly relevant to policy evidence; it does not reveal an
input schema or establish retry-operation coverage. Full text and artifact were
not obtained in this pass. CLI, dependencies, licensing, exact expected results,
capture requirements, operation linkage, and adapter feasibility are **unknown**.
No feature absence or originality claim follows from its abstract.

## Concrete next actions and stopping boundary

1. Obtain the IEEE paper through an authorized publisher/library copy or an
   author-provided manuscript, and obtain its actual artifact link/version/license.
   Human TODO: supply that copy/link if accessible; no account credentials or
   unverified repository URL is requested. Do not guess a Negoguard package name.
2. For a full observability reproduction, reconcile the verification-script
   discrepancy and select a precise paper claim/fixture contract. The extraction
   trial above is completed; included frozen-summary checks would still not
   reproduce the paper's live experiments.
3. Add/review actual packet recording and a per-connection capture adapter; prove
   manifest/schema compatibility on H, C, HRR, incomplete and overlapping-connection
   recordings before scoring campaigns. Never derive the baseline input from the
   classifier under test or fill unknowns from predictions.
4. Record unavailable/incompatible baselines explicitly. Continue independent
   wire-checker and operation/per-connection studies without inventing an execution
   result; keep prior-art novelty and replication gates open until evidence closes
   them. This document alone does not approve a full campaign or publication claim.
