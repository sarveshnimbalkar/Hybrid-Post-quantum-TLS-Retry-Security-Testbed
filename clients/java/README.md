# Phase 3 JSSE client implementation checklist

Baseline: `41c631db277d591fea9a36764d6c32353fbc8ff6`.
This directory was absent at baseline. Existing parent files are excluded.
User authorized Phase 3 implementation, tests, review and local commits; this
worker makes no commits or pushes. EGM Combined routes this bounded component to
EGM Lite execution; the parent's authorization supplies the implementation gate.

- [x] Build pinned JDK 25.0.5.0.3 without an OS installation; verify download SHA256.
- [x] Implement direct SunJSSE TLS 1.3 sockets with explicit named-group controls,
  custom-CA and localhost verification, one HTTP POST per connection and a total
  five-second deadline per connection.
- [x] Validate CLI and JSON/base64 stdin; preserve payload bytes and operation ID.
- [x] Implement separately labeled explicit wrapper retry/narrow/guard profiles.
- [x] Run offline contract tests and explicit single-connection H/C capability
  probes, including a regression check for late close alerts.
- [x] Document exact executable/output contract and remaining empirical limits.

Deferred: retry behavior campaign is prohibited until the parent freezes and
locally commits predictions. Configuring groups is not wire verification.
`negotiated_group` is unavailable through the public SSLSession API and remains
null; server/wire evidence must independently supply it. Parent coordinates
fresh-context review after collecting this component's diff.
