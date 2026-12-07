# Security and responsible use

This is research software for synthetic payloads and loopback endpoints under
the operator's control. It is not a production TLS service or a certification of
client security. Run fault injection only in that local fixture. Do not use real
credentials, personal data, production traffic, or third-party targets.

The seeded unguarded arm and narrowing wrappers intentionally exercise unsafe
policy behavior. Their results are positive controls, not evidence of a newly
discovered vulnerability in a TLS implementation. Read the
[limitations](limitations.md) before interpreting a verdict.

## Reporting a possible security issue

If the repository's GitHub Security tab offers **Report a vulnerability**, use
that private reporting route for sensitive details. Availability has not been
verified; this document does not claim that private reporting is enabled.
If the route is unavailable, open only a nonsensitive public issue asking for a
private reporting channel. Withhold exploit details, credentials and private
traces until a private channel is agreed. Ordinary reproducibility bugs with
synthetic data can be reported in a public issue.

Include the affected commit, operating system, tool versions, minimal synthetic
reproducer, observed versus expected behavior, and any relevant evidence hashes.
Check logs and paths for sensitive information before sharing them. Keep original
records intact; provide a clearly labeled redacted copy where necessary.

No supported-release matrix, response deadline, bounty, or coordinated-disclosure
timeline is promised. A report requires assessment before it is described as a
confirmed security defect. This policy does not authorize testing other systems.
