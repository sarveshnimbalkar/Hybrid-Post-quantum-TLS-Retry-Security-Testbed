# Artifact appendix

Draft for human scientific review; all source bindings below require named human verification before submission. [claim:C301] [evidence:E007]

## Code, demonstration and measured campaign

The source repository is https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed, with the current published source checkpoint recorded as ed2119e36461103937c564550068506b95f04b48. Original project code uses MIT; CITATION.cff describes software attribution rather than a paper DOI or release. The full raw campaign archive and local preregistration tags are not published with that source. [claim:C302] [evidence:E004]

The documented Docker demonstration starts on Linux with Docker Engine, the Compose plugin, Make and Git. After cloning the repository, run the commands below. These are reproduction instructions, not a new execution record. [claim:C303] [evidence:E004]

```sh
make demo
make test
make campaign BOUND=2 REPEATS=1
```

The default demonstration is curl-based and writes a fresh report under artifacts/demo/<run-id>/report.html. Building requires downloads, while experiment containers have no external network and use loopback, a read-only root filesystem and a writable evidence mount. The bounded campaign target is a v1 campaign, not the three-stack repeat experiment. The recorded Phase 5 audit did not run the updated Docker build or new remote CI workflow, and Phase 4 Linux/container reproduction remains unverified. [claim:C304] [evidence:E004]

The real-client setup is separate: scripts/build_phase3.py validates cached Windows toolchains and builds the Go and Java adapters without downloading or installing them. The selected TLS implementation families are OpenSSL-backed curl, Go crypto/tls and SunJSSE. The registry contains three curl settings and four explicit wrapper profiles for each of Go and Java. Default labels retain the configured hybrid offer and laboratory constraints; Java default is a direct socket, not the stock Java HTTP client's retry policy. [claim:C305] [evidence:E003,E004]

A new campaign requires selected executable paths, successful bound H-only and C-only capability probes, a newly frozen manifest and separately recorded Git preregistration before acquisition. evaluate_v3 exposes capabilities, freeze and run modes; repeat_v4 adds annotated-tag binding, repeats and resumable execution. Scapy is an offline observer dependency pinned in requirements-phase4.txt. The existing campaign cannot be reproduced merely by running the default demo. [claim:C306] [evidence:E003,E004]

## Frozen evidence and interpretation

The retained repeat manifest fixes thirty trials per selected case/configuration cell and concurrency three: 6 × 11 × 30 = 1,980 attempted executions. The canonical local dataset is artifacts/phase4-n30/{manifest,results,summary}.json, with per-run evidence under runs/. It retains eleven invalid fault scenarios and a scenario-valid subset of 1,969 rows; unsuccessful scenarios were not replaced. Prior Phase 3 and feasibility outcomes were known, so this is not blind replication. [claim:C307] [evidence:E001,E003]

The annotated local tag phase4-prereg-n30-20261206 binds acquisition commit cbc9fedf840e92b1c48aef1cd1ce756cc42bc6eb. It is unsigned and unpublished. The report records canonical JSON manifest SHA-256 e31fe25f0d955423608a2655e428d2f5a818cbb15804030643092d1990f00aa0 and results SHA-256 b0d520eef45ce071724361a60d3745d850a118f6a835aa4ddf9d217eafbefd85. A local tag/hash establishes a retained binding, not independently authenticated prior publication. [claim:C308] [evidence:E001,E004]

Original acquisition code and pins must be resolved against that recorded checkpoint. Phase 5 moved pilots to archive/topic-selection/, moved consent implementation to contrib/recovery/, retained compatibility imports and expanded runtime source provenance to include the implementation. The latest source tree is therefore not expected to match the frozen acquisition manifest. Reproduction must preserve historical manifests rather than rewrite their hashes to match newer code. [claim:C309] [evidence:E003,E004]

Operation directories retain raw invocation output, wire observations, server plaintext journals, case/environment records, verdicts and artifact hashes. Ephemeral private-key files are excluded from the generated artifact manifest, but local setup directories contain disposable keys; manifest exclusion is not sanitization of a full directory archive. A key-free distributable full raw-evidence archive remains pending and must be prepared separately before publication. [claim:C310] [evidence:E003,E004]

The original comparator is pqc_model/compare_v4.py. Reported historical posthoc results bind the eligible-unlinked-posthoc-2026-12-06 source hashes; the maintained analysis/phase4/ implementation is the later 2026-12-07-hardened revision, whose offline reassessment preserved these outcomes. Historical output locations under artifacts/phase4-posthoc/ remain provenance records. Both use recorded streams and trusted fixture evidence; independent parsing is not independently captured ground truth. Reference inconclusives and all original prediction disagreements remain visible. [claim:C311] [evidence:E001,E003,E004,E005]

Human author identities/order and contributions, funding and sponsor roles, conflicts, venue-specific AI disclosure and final scientific approval remain unresolved for the paper. Software citation metadata does not supply these declarations. This appendix is a locally drafted account with machine-inspected source bindings and human verification pending, not a submission-ready artifact or authorization to publish raw data. [claim:C312] [evidence:E004,E007]
