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
4. **Send the request.** Curl performs the encrypted transfer and certificate
   checks on the connection carrying the request.
5. **Record evidence.** Collect client logs, wire observations and the bytes
   returned by the server's plaintext reads, including data from rejected requests.
6. **Decide whether to stop or retry.** Continue only when complete evidence
   establishes zero receipt and the original policy still permits the next attempt.
   A backup transfer also needs a valid one-use approval.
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

Open PowerShell and go to the project folder:

```powershell
# Change to your repository checkout first

# Run the automated tests
python scripts/check_suite.py

# Run a small experiment campaign
python -m pqc_model.evaluate_v1 --bound 1 --repeats 1 --output artifacts/demo
python scripts/check_suite.py --campaign artifacts/demo/summary.json

# Try the interactive backup-approval example
python -m pqc_model.controller --recovery
```

Use a Python interpreter whose TLS library supports the configured groups, plus OpenSSL and an OpenSSL-backed curl with the required capabilities. Set `PQC_CURL` and `PQC_OPENSSL` before starting Python to select explicit executable paths when discovery is unsuitable. Use `python3` in place of `python` when that is your interpreter command. See the [current runner status](docs/PHASE1_STATUS.md) and [working-model guide](pqc_model/README.md). The strict suite gate rejects skipped tests.

The example saves its campaign under `artifacts/demo/`; without `--output`, campaigns use `pqc_model/runs/` and print their location. Use a new output directory for each run.
Open the saved `report.html` to inspect results. Keep the other evidence files
with it; the HTML report alone is not the experiment record.

## Current status and limits

Retained native Windows and Kali logs each report 145 passing tests without skips. The retained Kali demo records 12 rows: 11 PASS and one expected seeded violation, with zero model mismatches, execution failures or observer disagreements. These records apply to the recorded source/environment, not automatically to later edits. See [current status and linked logs](docs/PHASE1_STATUS.md). The earlier [Phase 0 baseline](docs/BASELINE.md) preserves the original 127-test Windows run and failing Linux run.

The current agreed use is **local-only research**. Isolated deployment remains
pending. The prepared isolation configuration is not an active installed
firewall, and this test server is not a publicly deployed production service.

Hybrid key agreement does not make the test certificates post-quantum:
authentication here uses conventional RSA certificates. Results from one local
TLS stack do not establish universal security or research novelty.

## Where to read next

- [Technical modules and commands](pqc_model/README.md)
- [Evidence meanings and limits](docs/evidence/README.md)
- [Validation and strict gates](docs/validation/README.md)
- [Current native and container status](docs/PHASE1_STATUS.md)
