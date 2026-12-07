# Limitations and interpretation

This testbed measures bounded synthetic loopback scenarios. A PASS means the
selected assessor's evidence rules found no violating receipt within that
record; it is not proof of universal TLS security. Incomplete or ambiguous
evidence must remain INCONCLUSIVE. Model predictions are hypotheses, and a
seeded fault or wrapper is not a discovered vulnerability.

## Coverage

The v2 finite model supports token sequences of depth 1–3, selected capability
transitions, two offer profiles, strict/compat policies and four named arms.
Enumeration is exhaustive only over that declared finite alphabet and pruning
rule. The v3/v4 real-client matrix selects six cases and eleven configurations;
it does not exhaust TLS state, client libraries or application retry behavior.

Experiments use fresh TLS sessions on a local controlled fixture. They do not
cover session resumption, 0-RTT, connection pooling, redirects, terminating
proxies, Internet paths or real middleboxes. Local reset/drop faults are specific
event-gated interventions, not a realistic distribution of network failures.
Hybrid key exchange does not make the fixture's RSA authentication post-quantum.

Toolchain and dependency pins document tested inputs, not perpetual compatibility
or security. They age; changing them needs fresh capability checks and a separate
campaign. Runtime fingerprints are not a complete dynamic-loader dependency
closure on every platform. Synthetic operation markers support fixture linkage;
they do not establish how production requests would be identified or correlated.

## Evidence and inference

Wire observations, server plaintext capture and operation records require
complete and consistent linkage. Missing mappings, truncated capture, teardown
errors and uncertain negotiated groups can limit conclusions. Shared capture and
trusted fixture records are not independently authenticated forensic ground
truth. A second parser on the same bytes adds parser diversity, not independent
acquisition. Transformed packet input with synthetic headers or timestamps does
not reproduce original packet timing or peer delivery.

Operating-system scheduling, socket teardown, concurrency and sleep/suspend can
affect measurements. Repeats on one shared host do not establish independent
trials; descriptive intervals do not remove that dependence. Selected
configurations and scenarios create selection bias, and a finite comparison
does not estimate general deployment prevalence or classifier accuracy.

Seeded unguarded/narrowing controls establish that selected instrumentation can
observe intentionally induced behavior. They do not identify vulnerable defaults.
Posthoc eligibility analyses and field ablations describe their finite inputs
and acceptance rules; they cannot prove a globally minimal evidence schema or
that request linkage is universally necessary. Preserve the distinction between
prior observations, frozen hypotheses, posthoc analyses and new measurements.

## Remaining Phase 4 gates

The [Phase 4 status](docs/PHASE4_STATUS.md) and
[results](docs/PHASE4_RESULTS.md) remain the detailed evidence records. In
particular, inaccessible IEEE verifier/full text prevents that comparison;
running an accessible passive parser does not reproduce its paper's experiments.
Approved compatibility-fallback false blocks remain unmeasured. Windows native
measurements do not certify the Phase 4 Linux/container path. Parser agreement
and zero directional disagreement counts do not establish accuracy against
independent ground truth. Original records remain unchanged after subsequent
code repairs, whose source hashes differ from acquisition hashes.
