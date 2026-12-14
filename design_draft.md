# Phase 3: measured behavior of real TLS clients

* Author: Sarvesh Nimbalkar
* Status: Draft — Overview and Goals awaiting review
* Date: 2026-12-03
* Baseline: `41c631db277d591fea9a36764d6c32353fbc8ff6`

## Overview

Phase 3 asks which named client configurations actually preserve the declared
hybrid TLS policy when an operation encounters a fault and may retry. It extends
the existing synthetic loopback testbed with measured client behavior. It must
not treat a deliberately programmed classical fallback as a discovered unsafe
default.

The source of requirements is the original improvement plan, section
"PHASE 3 - REAL CLIENT ARMS", and the existing
[phase architecture](docs/PHASE_ARCHITECTURES.md#phase-3--real-client-arms).
These requirements are already supplied; a new brainstorming exercise is not
needed. This draft begins the egm-combined → egm-draft route.

## The Problem

Phase 2 tests scripted controls using one curl/OpenSSL stack family. Its tests
and live smoke results validate those controls, but do not show what independent
clients do by default, or which retry options change delivery behavior.

Automatic retries can create multiple TCP connections inside one client
invocation. The current attempt lifecycle must not assume one invocation always
means one connection. Otherwise fault targeting, capability transitions and
request-to-connection linkage can become misleading. The technical plan must
resolve this before implementing client adapters.

## Goals

- Cover at least three independent TLS implementations and six explicitly
  named, version-pinned configurations. Different wrappers using OpenSSL do not
  increase the independent-stack count.
- Include stock curl, curl retry options and a clearly labelled wrapper that
  changes offered groups after failure. Keep the seeded bypass and project guard
  as separate controls.
- Admit a client only after demonstrating offered-group control and observed
  negotiated-group evidence. Record exclusions and failed feasibility checks.
- Freeze and locally commit predictions before third-party behavior experiments.
  Record capability probes separately from those experiments; do not derive
  predictions from a completed outcome and call them preregistered.
- Run matched scenarios with the same original policy, request bytes, fault
  specification and endpoint behavior. These are separate executions, not the
  same TLS sessions.
- Report a configuration × stack × sequence matrix, violations, incomplete
  evidence and prediction mismatches. A measured safe default is a valid result.
- Retain synthetic payloads, loopback endpoints, disposable test certificates,
  immutable policy and pre-parser plaintext receipt as project boundaries.

## Non-Goals

- No public targets, installed system trust or real credentials.
- No claim of a real vulnerability based only on the seeded fallback.
- No Phase 4 independent-observer or N=30 acceptance claim in this phase.
- No novelty, publication or production-service claim.
- No push without a separate explicit authorization for Phase 3.

## Initial local inventory

These are read-only command observations, not TLS capability or independence
certification:

| Tool | Observed locally | Eligibility |
| --- | --- | --- |
| Node | v24.13.0; reports OpenSSL 3.5.4 | Unverified; not a new independent implementation merely because it is Node |
| MSYS Python | 3.14.7; reports OpenSSL 3.6.4 | Existing OpenSSL-family candidate, not an independent-stack addition |
| Java launcher | Java 1.8.0_391 | Group control, hybrid support and compiler availability unverified |
| Go | Not found in PATH; usual Windows install executable absent | Not installed at the locations checked; other locations and VM unexamined |

Commands used: PowerShell `Get-Command`, `Test-Path`, Node
`process.version/process.versions.openssl`, `java -version`, and MSYS Python
`sys.version/ssl.OPENSSL_VERSION`. No client behavior campaign has run.

## Open Questions

- Which additional TLS implementations can meet both group-control and
  negotiated-group observation requirements in an isolated reproducible runner?
- How will one client invocation's multiple connections be captured and linked
  to one operation without forcing retries in the project's controller?
- Which explicit runtime/backend versions will be pinned for each eligible arm?

## Workflow handoff

Active workflow: egm-draft, Overview and Goals section. User instruction to start
Phase 3 supplies the phase objective; this document is not yet an approved
architecture. Next action: review this section, then draft and choose the
technical architecture under the selected skill's section gate. No production
source files, commits or remote state were changed for Phase 3.
