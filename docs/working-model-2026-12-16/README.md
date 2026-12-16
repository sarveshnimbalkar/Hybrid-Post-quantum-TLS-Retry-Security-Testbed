# Working-model engineering record — 16 December 2026

Scope: exact behavior preservation, local commits, and functional Linux ARM64
client tooling. Paper writing and publication remain on hold. The earlier
malformed-input verdict fixes are proposals outside active code, as requested.

| Module / change | Characterization / review | Complexity or status |
| --- | --- | --- |
| Comparator | 16,000 full-output comparisons; malformed-case behavior retained | classify 104 to 9; typed JSON boundary |
| Execution validator | 4,782 comparisons, six new characterizations; independent 2,680 checks | maximum helper 14 |
| Evaluator | 80-case frozen outputs; independent 7,160 comparisons including 731 matching exceptions | maximum 15 |
| Runtime | Exception/cleanup differential expanded to Go, Java and all three curl profiles | maximum 15 |
| Controller | Thirteen deterministic execution/recovery scenarios; independent review | maximum 14 |
| Curl adapter | Six original scenarios and 420 independent differential cases | transfer 18 to 13 |
| Fault relay | Fourteen scenarios, delegation and 72 independent comparisons | forward 22 to 13 |
| Plaintext server | Framing/capture differential and 527 independent split-boundary checks | handler 26 to 13 |
| Audit tooling | Fresh output, fail-stop, atomic reports, strict suite and source/control hashing | make audit; optional --golden |
| Linux Go/Java | Verified archives, input-drift guard, output hashes and offline builds | eleven-profile registry and three-stack capabilities |

Comparisons preserve full deterministic outputs, reason order, side effects and
exception class/messages in the exercised domain. Real elapsed times, temporary
directory names and traceback frames are not byte-equality claims. Independent
agents shared the filesystem; these are scoped reviews, not global verification.

| Final gate | Observed result / retained record |
| --- | --- |
| Strict pinned TLS suites | 364 core + 22 legacy + 19 analysis = 405 passing; zero skips; strict-suite-verified.log |
| Offline audit/property suite | 26 passing; final-audit/audit.stderr |
| Coverage controls | 45 focused tests; comparator 153/163 lines, assessor 273/284; each exceeds unchanged 90% gate |
| Mutation controls | 3/3 killed before and after; none survived/invalid/timed out; only these three operators measured |
| Golden reassessment | 66 Phase 3 + 1,980 Phase 4 rows, 27,466 artifact hashes; extraction/ablations/mismatches/posthoc hashes unchanged |
| Expanded Ruff / format | C90(max15), B, SIM, UP, S enabled; checks pass with narrow documented exceptions |
| Strict mypy | Eight configured modules pass; imports skipped and heterogeneous JSON boundaries explicitly retain Any |
| Go | 1.27.4 linux/arm64 tests, vet and race detector pass |
| Java | JDK 25.0.5.0.3; 29 contract assertions and four CLI tests pass |
| Capabilities | curl, Go and Java each admitted for groups 4588 and 29; binding verifier passes |

The finalized Linux build also verifies unchanged pre/post source and toolchain
inputs and hashes all six generated executable/class/registry outputs. Preflight
records remain under separate fresh build identifiers; no saved run was replaced.

The initial Docker check failed because Docker was closed; it was started and
the required suite completed. An earlier full-audit run detected concurrent
typing edits and was invalidated; final-audit is the accepted stable-tree run.
A development property incorrectly assumed both classifiers required the same
fields; that assumption was removed, documented, and replaced with each actual
contract. No expected failures or skips remain in accepted runs. A review-only
host invocation also failed on unsuitable system OpenSSL; authoritative live
checks above use the pinned container and retain those failures separately.

| Quality dimension | Evidence-based assessment |
| --- | --- |
| Correctness | Golden equality and bounded characterizations pass; behavior-changing legacy findings remain proposals |
| Tests | Strict live gates, bounded Hypothesis properties, per-classifier coverage and three mutation controls pass |
| Structure | Named orchestration/rule helpers reduced targeted complexity; legacy/reference exceptions are explicit |
| Readability | Ordered reasons and lifecycle boundaries retained; lint exception rationale recorded in working-model-2026-12-14/lint-triage.md |
| Typing/lint | Eight strict modules and expanded lint; whole-project static typing is unfinished |

No numerical 9/10 score is justified by a validated rubric. Reports in reviews/
bound security, lifecycle and enumeration coverage; they do not establish race
freedom, universal parser strictness or absence of defects. Operator-selected
executables and filesystem access remain trusted boundaries. No new vulnerability
in a client library is claimed.

Next technical work includes the full Linux N=30-per-cell repeat comparison,
causal investigation of historical Windows Java failures/invalid fault scenarios,
and approved compatibility false-block/guard-cost measurements. These were not
substituted with single capability probes. Behavior-changing repairs require a
separate user decision. Human research/source/authorship gates remain open.

Use [the Linux client guide](../LINUX_ARM64_CLIENTS.md), `make quality`, and
`make audit QUALITY_PYTHON=.venv-quality/bin/python AUDIT_ARGS=--golden`.
The Mac launcher also provides `./project.sh audit` and `./project.sh phase3-build`.
The commit index is module-commits.json. No push, tag publication or submission
was performed. Original research records and frozen expected hashes were preserved.
