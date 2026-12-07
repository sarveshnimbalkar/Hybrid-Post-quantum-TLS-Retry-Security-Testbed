# Project explained simply

## What is this project?

This is a **Hybrid Post-Quantum TLS Retry Security Testbed**. It runs small
experiments on your own computer to study whether retrying a failed encrypted
request follows the original security rules.

It is a security research program, rather than a trained machine-learning model.
It uses synthetic data and local test servers. It does not send real customer
data to an Internet service.

## What question does it investigate?

Suppose a connection fails while sending a request. Is it safe to try again?

A failure message alone cannot answer that question: the server might already
have received some data. A retry could also accidentally choose weaker
encryption or an unauthorized backup server.

This project records what happened and checks whether another attempt is allowed.

## How it works

1. **Create a request.** Give the synthetic payload an ID and a content hash.
2. **Freeze its rules.** Record the permitted encryption groups, destinations
   and maximum number of attempts.
3. **Start local services.** Create a test server and a relay between client
   and server. The relay can interrupt a selected part of the handshake.
4. **Send the request.** The demo uses curl; the separate real-client study also
   uses Go and SunJSSE configurations. Each selected client performs the encrypted
   transfer and certificate checks on the connection carrying the request.
5. **Record evidence.** Collect client logs, wire observations and the bytes
   returned by the server's plaintext reads, including data from rejected requests.
6. **Decide whether to stop or retry.** Continue only when complete evidence
   establishes zero receipt and the original policy still permits the next attempt.
   The peripheral recovery experiment additionally requires one-use backup approval.
7. **Write a report.** Compare observed behavior with predictions made before
   the experiment, and save JSON and HTML results.

```text
Request + fixed rules
        |
        v
Client --> fault relay --> local TLS server
        |                         |
        +-------- evidence -------+
                       |
                       v
            Check receipt and policy
                       |
             Stop or permitted retry
                       |
                       v
                 Saved report
```

“Zero receipt” refers to the server's observed plaintext-read boundary. It is
not a claim that no network packet or encrypted byte reached the machine.

## Understanding the results

| Label | Meaning |
| --- | --- |
| **PASS** | Evidence supports policy-compliant receipt or verified zero receipt. It does not necessarily mean the request completed. |
| **VIOLATION** | Corroborated receipt used a disallowed group or rejected identity. |
| **INCONCLUSIVE** | Evidence is missing, inconsistent or insufficient for a safety conclusion. |

Completion is reported separately: a request may complete, be blocked before
sending, fail, or have an uncertain outcome.

Some experiments **deliberately bypass a group guard** to test whether the
checker detects unsafe behavior. These are labelled seeded controls. Their
expected violations are not evidence of a discovered curl vulnerability.

## How to run it

On Linux with Docker, the Compose plugin and Make, go to the project folder:

```sh
make demo
make test
```

Use a Python interpreter whose TLS library supports the configured groups, plus OpenSSL and an OpenSSL-backed curl with the required capabilities. Set `PQC_CURL` and `PQC_OPENSSL` before starting Python to select explicit executable paths when discovery is unsuitable. Use `python3` in place of `python` when that is your interpreter command. See the [current runner status](docs/PHASE1_STATUS.md) and [working-model guide](pqc_model/README.md). The strict suite gate rejects skipped tests.

The demo saves its campaign under a fresh `artifacts/demo/<run-id>/` directory. See the [reproduction guide](docs/REPRODUCIBILITY.md) for native Windows/Linux commands and tool requirements.
Open the saved `report.html` to inspect results. Keep the other evidence files
with it; the HTML report alone is not the experiment record.

## Current status and limits

See [current status and linked logs](docs/PHASE1_STATUS.md) for source-specific test and campaign results. The earlier [Phase 0 baseline](docs/BASELINE.md) preserves the original 127-test Windows run and failing Linux run. Historical totals do not describe every later checkout.

The current agreed use is **local-only research**. See the recorded container
verification status and [isolation boundaries](docs/FIREWALL.md). These controls
are not an installed host firewall or a publicly deployed production service.

Hybrid key agreement does not make the test certificates post-quantum:
authentication here uses conventional RSA certificates. Results from one local
TLS stack do not establish universal security or research novelty.

## Where to read next

- [Architecture and workflow](docs/ARCHITECTURE.md)
- [Reproduce the demo](docs/REPRODUCIBILITY.md)

- [Technical modules and commands](pqc_model/README.md)
- [Evidence meanings and limits](docs/evidence/README.md)
- [Validation and strict gates](docs/validation/README.md)
- [Current native and container status](docs/PHASE1_STATUS.md)

Current engineering status and test counts: [Phase 5](docs/PHASE5_STATUS.md).
Legacy pilots are archived; recovery consent is a separate contrib component.
