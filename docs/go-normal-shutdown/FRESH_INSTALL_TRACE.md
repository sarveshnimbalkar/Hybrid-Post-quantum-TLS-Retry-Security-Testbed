# Fresh-install startup trace attempts

A separate fresh amd64 Windows VM was installed from the pinned image with two vCPUs, 6 GiB RAM, a new 64 GiB disk, no NIC or host shares, and the original 52-file bundle unchanged. Its first-login trace did not complete. The two recorder failures and the later successful lifecycle capture are preserved separately.

| Attempt | Actual outcome |
| --- | --- |
| Uninterrupted fresh first login | Elevated WPR `-profiles` exceeded its 30-second recorder timeout; handling completed after 33.26 s. No Go launch or ETL. |
| Later login, recorder-management budgets 120/120/180 s | WPR enumeration passed in 1.40 s; GeneralProfile.Verbose.File start failed with 0x80070032, request not supported. No Go launch or ETL. |
| Later login, transient Kernel-Process lifecycle ETW | Captured the VM's first Go launches: 4.755 s, 0.144 s, 0.143 s; all exit 0 with original 30-second Go deadline. |

The lifecycle ETL is 917,504 bytes. Windows tracerpt decoded it successfully. The filtered summary contains three Go process starts, image loads, image unloads and process exits. This capture has process/thread/image lifecycle coverage, not sampled CPU stacks. It is explicitly not an uninterrupted first-login capture. Recorder-management timeouts changed only outside the pinned Go probes; the Go executable, arguments, default environment and deadline stayed unchanged. No TLS requests, fault injection or group narrowing occurred.

The original Go cold-start timeout remains unexplained and was not reproduced by the captured launches. The fresh WPR timeout is a separate recorder failure and does not prove a shared cause. No production fix is justified by these records. A full first-login GeneralProfile capture remains blocked by recorder startup/support in this VM.

Curated records and controller sources are in windows-amd64-fresh-trace/. Raw ETL/XML and the complete capture hashes remain in the private local setup directory and its backup. All original 157 source/golden hashes and previous acceptance records verified unchanged. Research paper on hold; nothing pushed. All VMs stopped.
