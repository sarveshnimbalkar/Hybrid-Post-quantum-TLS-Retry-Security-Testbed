# Bounded related-work evidence record

LOCAL UNPUBLISHED DRAFT — machine_checked; human_verification_pending. Checked 2026-12-07. This is a targeted source comparison, not an exhaustive literature review or a novelty finding. Source-reported statements below are not independently reproduced results. A blank or unresolved feature is never evidence of absence. Bibliography and claim verification by an accountable human remain pending.

The scoped implementation follows EGM Lite execution under the existing project authorization. The scientific-writing evidence workflow was applied locally; only public identifiers and public source URLs were queried externally. Historical `docs/PHASE4_PRIOR_ART.md` supplied discovery context, not verification of current external claims.

Evidence ID mapping: RW1=E100, RW2=E101, RW3=E102, RW4=E103, RW5=E104, RW6=E105, RW7=E106; process attribution=E107. Machine-readable metadata is in `related-work-sources.json`.

## Comparison

`UNRESOLVED` means this review has no affirmative full-text evidence adequate for that cell; it does not mean the feature is absent. Locators identify section and paragraph opening or named list item, avoiding unstable browser line numbers. Each populated cell is source-reported unless explicitly marked access-observed.

| Work / evidence ID | Unit: connection / operation | Retries | Fault injection | Exhaustive generation | Delivery evidence | Artifact available |
| --- | --- | --- | --- | --- | --- | --- |
| IEEE CNS candidate / RW1, supplied DOI `10.1109/CNS69863.2026.11720907` | UNVERIFIED - needs human | UNVERIFIED - needs human | UNVERIFIED - needs human | UNVERIFIED - needs human | UNVERIFIED - needs human | UNVERIFIED - needs human |
| Observability preprint / RW2 | Session and endpoint (§3.1, paragraphs beginning “ΣP is passive” and “ΣA is active”) | At most one retry per probe; 30-second backoff (§6.3, “The campaign policy”) | Truncated captures, varied packet layout, temporal drift and degraded HRR (§5.3, corresponding list items); not an assertion of adversarial network execution | UNRESOLVED; §5.1 describes a finite scenario suite, without establishing exhaustive generation | UNRESOLVED; no receipt-equivalence claim established | Public repository observed RW3; paper §13, “The artifact is organized” |
| Eclipse Vert.x official manual / RW4 | TLS handshake (“Post Quantum Cryptography”, STRICT bullet) | Initial connection attempts configurable; disabled by default (“Configuring connection attempts”, first paragraph, note and final paragraph) | UNRESOLVED | UNRESOLVED | UNRESOLVED | Official repository linked by manual introduction; execution not performed |
| PQTLS Lab / RW5 | Per-connection JSONL (README “Results format”, opening sentence) | UNRESOLVED | netem delay/loss/MTU tooling (README “Network experiments”, commands); measured results not established | UNRESOLVED | Framed request/response lifecycle and byte fields (README “Architecture”, sequence diagram; “Results format”); receipt equivalence UNRESOLVED | Public source repository observed; no execution here |
| Implementing and Measuring KEMTLS / RW6 | Client-to-server connection (§4.2 p.10, first paragraph) | UNRESOLVED; repeated measurements are not automatically retries | UNRESOLVED | UNRESOLVED | Application-data send/receive timing included (§4.2 pp.10–11, paragraph “To reduce” and flight lists); receipt equivalence UNRESOLVED | §4.1 p.10 links measurement code; public repository RW7 observed |

## Source-specific bounds

RW1: the supplied candidate title is *When Hybrid TLS Is Not Enough: Parser Robustness, API Exposure, and Policy Drift in Post-Quantum TLS 1.3*, associated in historical notes with Negoguard. This pass could not open the DOI resolver, IEEE document or PDF endpoint. Title, authors, publication metadata, full-text contents, artifact and overlap need human verification. No author list is guessed and no comparison cell is populated from an abstract or historical notes.

RW2: José Luis Delgado, *Observability for Post-Quantum TLS Readiness: A Multi-Surface Evidence Framework*, arXiv:2605.02978v1 (4 May 2026), is a preprint. Its finite benchmark is source-reported; this review does not reproduce it. Public-probe retries must not be confused with application-operation linkage. RW3 README “Quick Start” and “Optional Live Replay” distinguishes frozen verification from live replay; neither was executed here. Phase 4's local extraction trial remains a separate, bounded experiment.

RW4: the opened manual displays version 5.2.3. The STRICT bullet says the group list becomes X25519MLKEM768 only; non-PQC clients fail the handshake. The following paragraph states unsupported engines fail. This is documented enforcement overlap, not proof about the project's client versions, operational retry safety, or minimal evidence. The separate versioned PqcEnforcementPolicy API page returned no readable body and supplies no table evidence.

RW5: README “Features”, post-handshake rejection bullet, reports negotiated-group checking on both peers before application data. The complete `docs/limitations.md` was opened: §5 “No results are published” says measurements have not been taken on identified hardware; §8 says cross-connection application replay is not prevented. Those are author statements, not this review's runtime findings. No policy-guard novelty follows from our seeded controls.

RW6: the accessible PDF labels itself an extended LATINCRYPT 2021 article; its historical algorithms/configurations are not evidence of current algorithm security or modern stack behavior. §4 concerns latency experiments, not an independently reproduced result in this project. The publisher/ePrint PDF failed to open; the opened version is the OpenCryptology mirror listed below.

## Sources opened

- RW1 attempted: [DOI resolver](https://doi.org/10.1109/CNS69863.2026.11720907), [IEEE document](https://ieeexplore.ieee.org/document/11720907), [IEEE PDF](https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber=11720907). Tool access errors; no full text read.
- RW2: [arXiv v1 full HTML](https://arxiv.org/html/2605.02978v1), especially §§3–6 and 12–13; targeted full-text inspection, not a line-by-line audit of all references.
- RW3: [observability artifact README](https://github.com/hypergalois/pqc-tls-observability), Scope, Measurement Workflow Thesis, Frozen Artifact Snapshot, Repository Layout, Quick Start, Optional Live Replay and Benchmark and Campaign Notes.
- RW4: [official Vert.x Core manual](https://vertx.io/docs/vertx-core/java/), complete relevant “Post Quantum Cryptography” and “Configuring connection attempts” sections; full manual was available, unrelated sections were not exhaustively audited.
- RW5: [PQTLS Lab README](https://github.com/N-Bermparis/pqtls-lab), Features, Architecture, Benchmarking, Network experiments, Results format, Limitations, Roadmap and Citation; [complete limitations document](https://raw.githubusercontent.com/N-Bermparis/pqtls-lab/main/docs/limitations.md).
- RW6: [Implementing and Measuring KEMTLS, accessible full PDF](https://opencryptology.org/2021/1019/versions/20240114T061328Z.pdf), title page and §§2–4, especially §4.1–4.3 pp.10–14. Full PDF obtainable; targeted reading, not complete citation audit.
- RW7: [measurement artifact README](https://github.com/claucece/KEMTLS-local-measurements), complete short README and file listing; source not executed.

## Writing-process attribution

The local scientific-writing skill materially guided this evidence ledger. Metadata checked from the [arXiv record](https://arxiv.org/abs/2609.00065): Timothy Kassis, Vinayak Agarwal, Yuhuan He, Darshil Patel and Aubrey M. Brueckner (2026), *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*, [doi:10.48550/arXiv.2609.00065](https://doi.org/10.48550/arXiv.2609.00065), latest record v2. This is process attribution, not TLS related work or a scientific-validation claim.
