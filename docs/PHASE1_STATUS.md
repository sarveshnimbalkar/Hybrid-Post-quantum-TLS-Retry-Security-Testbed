# Phase 1: portable local research runner

The native Windows and Kali runners are verified. Container deployment is pending; this is not a claim of production readiness or completion of later research phases.

## Verified results

- Windows: 145 tests passed, zero skips, 37.232 seconds. See [raw log](baseline/windows-portable.log).
- Kali VM: 145 tests passed, zero skips, 35.524 seconds. See [raw log](baseline/linux/pqc-linux-portable.log).
- Native Kali `make demo`: 12 rows across six cases, 11 PASS and one intentionally seeded VIOLATION; zero model mismatches, execution failures, or observer disagreements. The strict summary gate accepted the run. See [raw log](baseline/linux/pqc-linux-demo.log).
- Independent code review: 18 focused tests passed without skips. See [review](PHASE1_CODE_REVIEW.md).

The original failing Linux baseline is retained. Tool discovery and offline interpretation of Windows trust paths were corrected without removing live certificate checks or skipping failing tests.

## Run locally

Use Python with TLS 1.3 support, OpenSSL and an OpenSSL-backed curl supporting the configured post-quantum group. Set `PQC_CURL` and `PQC_OPENSSL` to explicit executable paths when PATH discovery is unsuitable.

```sh
make test
make demo
```

On Windows, use the selected Python interpreter with `-B scripts/check_suite.py`; the PowerShell launcher also accepts an explicit `-Python` path. Generated evidence stays in ignored `artifacts/`; do not publish generated private keys.

## Pending gates

The Dockerfile, restricted Compose runner and GitHub Actions workflow are implemented but have not been executed. Native Linux success does not establish container success. Docker is absent in the tested VM. Dependency packages are not fully version-locked even though the base image, TLS source archives and CI actions are pinned.

The current evidence covers a synthetic loopback harness using one TLS stack. It does not demonstrate independent multi-stack reproduction, novelty, or public service security. Later phases in the research plan remain outstanding.
