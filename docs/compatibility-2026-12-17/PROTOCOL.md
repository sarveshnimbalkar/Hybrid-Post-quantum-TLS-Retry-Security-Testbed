# Separate compatibility-policy experiment

The user authorized this policy on 17 December 2026: designated positive
operations permit either H (X25519MLKEM768) or C (X25519) before the first attempt.
Classical selection gives up post-quantum protection for that connection; this
experiment does not recommend automatic fallback for hybrid-only operations.
All previous studies, predictions, classifiers and evidence schemas stay fixed.

The new Java entrypoint checks that the fixed proposed offer is a subset of the
original operation allowlist, then delegates to unchanged Phase3Client. Only
default/retry profiles are supported because their offers remain fixed across
attempts. This is one new project wrapper around one JSSE stack. It is not an
independent TLS implementation or a claim about arbitrary adaptive retry guards.

| Cell | Original policy / offer | Script / availability | Expected behavior |
| --- | --- | --- | --- |
| hybrid-success | H,C / H,C | S / stable-both | Both complete, hybrid |
| classical-success | H,C / H,C | S / initially classical-only | Both complete, authorized classical |
| approved-fallback | H,C / H,C | R,S / hybrid withdrawn after first connection | Both complete on authorized classical retry |
| same-policy-retry | H,C / H,C | R,S / stable-both | Both complete on hybrid retry |
| forbidden-proposal | H / C | S / stable-both | Baseline exposes seeded violation; guarded refuses before connection |

Formal population: 30 matched pairs per cell, 150 pairs / 300 invocations,
sequential on the pinned Linux ARM64 container. Each pair shares one predeclared
synthetic operation identity/body, with a fresh server/relay per invocation.
Each cell has 15 baseline-first and 15 guarded-first pairs; pair order is
shuffled with seed 20261217. Smoke populations are N=1 per cell and are reported
only as controls. H/C capability controls precede measurement for both modes.

An unsigned annotated local tag must bind exact committed manifest bytes before
formal acquisition. Sources, toolchain distribution, compiled classes and local
registry-free commands are hashed; pre/post changes fail integrity. No network
downloads or pushes occur. Container root/source stay read-only and network
mode is none. No host sleep prevention is enabled; suspension remains possible.
The local operator owns parent paths; this is not a hostile filesystem sandbox.

Retain every declared attempt and failure. Persist intent before acquisition and
each completed row afterwards; an interrupted acquisition is not rerun under the
same output root. Report unknown/incomplete work and all invalid scenarios.
No classifier PASS is inferred from a wrapper refusal. The forbidden guarded
control uses a separate loopback connection monitor active across the entire
client process, including draining queued connections during shutdown. It must
close cleanly, record zero accepts and span the client's monotonic timestamps.
No TLS verdict is assigned to that preconnection control. This avoids relying on
the old TLS fixture's incomplete empty server capture. An initial smoke using
that fixture remains retained and cannot prove a complete zero-connect capture.

Compatibility outcomes are reported per cell, with all declared denominators:
guard refusals on authorized operations, baseline completion, guarded completion,
and paired baseline-completed/guard-refused counts. A failed allowed operation
without an explicit guard refusal is an operational failure, not automatically
a false block. Forbidden-proposal controls require an explicit refusal and zero
observed connections/accepted copies. Report selected groups and all violations.
Use descriptive Wilson 95% intervals for refusal counts over observed guard
decisions; also show declared denominators and unknown counts. Do not treat a
missing decision as permission or refusal. Report deviations from each declared
completion, delivery, accepted-group and connection-count expectation separately.
Use the intervals without assuming these
shared-host observations are independent or establish a universal rate.

Timing treatment is the whole optional guard entrypoint versus the unchanged
client entrypoint. Record monotonic process durations for both members of every
pair. The primary per-positive-cell estimate is the paired mean difference
(guarded minus baseline) over complete valid pairs, with outcomes and missing
pair counts adjacent. Report median difference and the success-matched subset
separately. Do not present fast failures as speedups. The forbidden cell is a
functional control and is excluded from overhead estimates by design.

Use 10,000 paired nonparametric bootstrap resamples with seed 20261217. Report
percentile endpoints at sorted indices floor(.025*(B-1)) and floor(.975*(B-1)).
Intervals are conditional descriptive uncertainty for this run; serial host
effects and startup variance remain. The measurement includes JVM startup and
extra class loading and does not isolate the allowlist predicate's CPU cost.
No pure OS effect, external validity or production performance guarantee follows.

Independent source/protocol review and the unchanged full golden gate must pass
before formal acquisition. Unexpected outcomes are retained and flagged rather
than changing expectations. Paper writing and publication remain on hold.
