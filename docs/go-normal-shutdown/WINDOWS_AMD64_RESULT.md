# Full amd64 Windows normal TLS acceptance

The repaired Go client passed the fixed twelve-request cohort on a full amd64 Windows kernel and amd64 processes on December 24, 2026. All twelve HTTP operations and strict shutdown assessments passed, with zero endpoint errors. The CPU was emulated by QEMU on this Apple Silicon laptop; this is not a physical amd64 hardware or performance result.

| Population | Result |
| --- | --- |
| Initial installed-Windows startup, two vCPUs | Go `--version` exceeded the unchanged 30-second timeout; zero TLS requests. Failure retained in `windows-amd64-kernel/startup-timeout/`. |
| Separate version inventory, settled one-vCPU guest | Exit 0 in 5.231 seconds; empty stderr; zero TLS requests; original bundle hashes unchanged. |
| First fixed TLS cohort, one-vCPU guest | Declared/observed/application/strict: 12/12; endpoint errors: 0; controller exit: 0. |

The cohort used the original controller, endpoint and assessments byte-for-byte, default profile, unchanged H,C group list, one attempt and one connection per operation, and three original body samples repeated four times. No fault injection, group narrowing, request retries, changed timeouts or ignored shutdown errors were used. A small wrapper selected a fresh output directory and recorded the VM configuration. Its source hash and the original controller hash are bound to the records. The cohort was not rerun to obtain a pass.

The guest ran kernel 10.0.26100 (24H2), Python 3.14.11 AMD64, OpenSSL 3.5.10 and the exact repaired Go 1.27.4 Windows amd64 executable already recorded in `cleanup-local-repair/builds.json`. The registry's raw ProductName says Windows 10 IoT Enterprise LTSC 2024 Evaluation; the installer/platform identify Windows 11. Raw values are retained. UTM 5.0.9 used q35, the effective Skylake-Client CPU, one vCPU, 6 GiB RAM, a task-owned 64 GiB disk, TPM/UEFI and no network interfaces or personal shares.

Provisioning observations are preserved separately. The initial `max` CPU override did not reach setup; the standard CPU model did. Generated unattended XML initially used an `ns0:` prefix rejected after reboot; correcting its default-namespace serialization allowed installation. A new version-only diagnostic initially omitted its embedded-Python script-directory import path; that diagnostic was corrected before the successful inventory. These were setup/diagnostic failures, with no TLS observations. The later one-vCPU pass does not isolate CPU count as the cause of the earlier startup timeout, because Windows startup state also changed.

The stock evaluation installation displayed an expired-license notice. Licensing controls and the clock were not changed or rearmed. The guest is stopped, and the one-time startup commands removed themselves. Private keys, credentials, OS media and VM disk images remain outside Git. Earlier Windows reset records and the prior ARM64/x64-compatibility cohorts are unchanged; this finite pass does not reconstruct the lost Windows installation or establish support for every Windows version. Physical amd64 hardware remains untested.

Recheck the saved records without launching requests:

```sh
.venv-quality/bin/python docs/go-normal-shutdown/check_windows_amd64.py
```

The verifier checks hashes, native kernel/process identity, the preserved startup failure, the version-only probe, original source/executable bindings, all twelve per-request assessments and the original 157 model-input/golden hashes. Verdict logic, schemas, predictions and golden data remain unchanged. The research paper remains on hold. Nothing was pushed and no remote workflow was dispatched.
