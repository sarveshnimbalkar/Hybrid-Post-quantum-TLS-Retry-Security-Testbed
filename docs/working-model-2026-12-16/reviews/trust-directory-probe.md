# Supplemental trust-directory probe

This final bounded probe is INCONCLUSIVE and is not an accepted security gate.
The wrong-CA case, SSL_CERT_DIR case, and explicit --capath case all returned curl
error 60. The intended positive directory control did not succeed, so these data
cannot establish whether the maintained adapters isolate the full backend trust
store. The local server also logged BrokenPipe errors after failed handshakes.

The reproduction, stdout JSON and stderr are retained unchanged. Future work
should first use distinct CA subject identities and establish a working positive
control; no causal explanation is established by this probe. Fixtures and keys
were temporary and removed. No production source, trust store, model verdict or
existing verification record changed. The 405-test pinned suite, golden gate,
source-only checks and prior capability admission remain independently accepted.
