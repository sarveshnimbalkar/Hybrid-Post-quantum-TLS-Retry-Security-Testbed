# Documentation

[Project home](../README.md) / Documentation

Start with the task you want to complete. The phase reports below are historical
records; you do not need to read them to run or understand the demo.

## Start here

| Goal | Read |
| --- | --- |
| Run the demo, tests, or a native installation | [Setup and commands](REPRODUCIBILITY.md) |
| Understand the components and data flow | [Architecture](ARCHITECTURE.md) |
| Interpret the findings and unresolved questions | [Results](RESULTS.md) |
| Look up a module or evidence rule | [Technical reference](REFERENCE.md) |
| Change the code or add an experiment | [Contributing](../CONTRIBUTING.md) · [Add a scenario](HOWTO_ADD_SCENARIO.md) |
| Understand safety boundaries | [Limitations](../limitations.md) · [Isolation](FIREWALL.md) |

## Learn the project in order

1. Read the [front page](../README.md) for the question and report labels.
2. Run the [small demonstration](REPRODUCIBILITY.md#linux-with-docker).
3. Read its HTML report alongside the saved evidence.
4. Follow the [architecture](ARCHITECTURE.md) into the component you want to change.
5. Use the [reference](REFERENCE.md) for exact contracts and the
   [scenario guide](HOWTO_ADD_SCENARIO.md) for extensions.

## Research and historical records

<details>
<summary><strong>Expand phase records, verification, and reviews</strong></summary>

These files describe their recorded source snapshots. A later phase report can
supersede an earlier status without changing what the earlier record observed.

| Stage | Records |
| --- | --- |
| Baseline | [Baseline](BASELINE.md) · [Resolution](PHASE0_RESOLUTION.md) · [Read coverage](PHASE0_SOURCE_COVERAGE.md) |
| Reproducible runner | [Phase 1 status](PHASE1_STATUS.md) · [Container review](PHASE1_CONTAINER_REVIEW.md) |
| Finite model extension | [Phase 2 status](PHASE2_STATUS.md) · [v2 model](model/README_V2.md) · [Release audit](PHASE2_RELEASE_AUDIT.md) |
| Real-client comparison | [Phase 3 status](PHASE3_STATUS.md) · [Results](PHASE3_RESULTS.md) · [Audit](PHASE3_AUDIT.md) |
| Repeat study | [Phase 4 status](PHASE4_STATUS.md) · [Results](PHASE4_RESULTS.md) · [Method limits](PHASE4_METHOD_LIMITS.md) · [Bug audit](PHASE4_BUG_AUDIT.md) |
| Engineering | [Phase 5 status](PHASE5_STATUS.md) · [Final audit](PHASE5_FINAL_AUDIT.md) |
| Roadmap | [Phase architectures](PHASE_ARCHITECTURES.md) · [Human research gates](HUMAN_TODO.md) |
| Retained evidence | [Phase 3 records](phase3-verification/README.md) · [Phase 4 records](phase4-verification/README.md) · [Recorded container example](../examples/phase1-container/README.md) |
| Earlier scoped audit | [Audit index](audit-25fa983/README.md) |

Local Phase 6 working files, when present under `paper/` and
`docs/PHASE6_STATUS.md`, include a paper draft, source-bound displays, claim
registries, and human verification gates. Their presence does not make the draft
submission-ready or establish that they are in the published source package.

</details>

## Keep documentation maintainable

- **Front page:** purpose, quickest demo, report meanings, and navigation.
- **Setup guide:** prerequisites, commands, outputs, and troubleshooting.
- **Architecture:** component relationships and active source boundaries.
- **Reference:** detailed v1 contracts; link to it rather than duplicating them.
- **Results:** explain recorded findings; link to original phase evidence.
- **Historical reports:** preserve source-bound observations and original data.

Update the owning guide when behavior changes. Keep machine-specific paths,
generated output, and running task checklists out of the front page.
