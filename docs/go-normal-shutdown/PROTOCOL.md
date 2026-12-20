# Normal Go shutdown observation: fixed plan

Purpose: locate the endpoint shutdown error relative to normal HTTP completion.
The client source and all existing endpoint I/O remain unchanged. This is not a
fault scenario, cryptographic assurance study or historical Java diagnosis.

- Native Windows AMD64 and macOS ARM64 runners; Go SDK 1.27.4 and Python 3.14.11.
- Twelve fresh normal operations per platform, cycling the three already-valid
  ASCII, Unicode/escaped-CRLF and approximately 2 KiB JSON message cases four times.
- Original `default` profile, fixed H,C initial configuration, one operation per
  process. No retry of a failed operation, no injected faults, no group changes,
  no socket-option/timeout/session-ticket changes and no explicit sleeps.
- Reuse the exact existing serve_one endpoint, certificate setup and command
  builder. Observe the handler through a worker-thread Python profile callback.
- Record monotonic and UTC timestamps for accepted TCP connections, handshake,
  response send, TLS unwrap/C shutdown and client process completion. Retain
  original client stdout/stderr and all endpoint observations.
- Separate HTTP completion from strict shutdown success. A reset remains a
  failed strict case and nonzero diagnostic exit; no suppression or PASS rewrite.
- Do not stop after a failure or run until a reset/success appears. Record all
  twelve planned cases once. Missing runtimes/source drift are failures.
- Profiling adds overhead and can perturb timing. These observations cannot
  estimate an uninstrumented flake rate or prove a pure OS cause. macOS is a
  functional comparison with different platform/runtime builds, not a causal
  control. If the reset does not recur, report it as not reproduced, not fixed.

All old client/harness/model source bytes and golden invariants must match their
saved hashes. The paper remains on hold. This plan is committed before hosted
observation. A prior local instrumentation smoke is recorded separately.
