# Local research isolation

The default Make targets use the restrictions in [compose.yaml](../compose.yaml). These are container boundaries, not an installed host firewall or a public service deployment.

| Boundary | Configuration |
| --- | --- |
| External runtime connectivity | `network_mode: none`; no published ports |
| Experimental traffic | Numeric 127.0.0.1 listeners inside the same container |
| Root filesystem | Read-only |
| Temporary test files | `/tmp` tmpfs, writable, executable, nosuid and nodev |
| Capabilities | All dropped; no-new-privileges enabled |
| Process user | Default UID/GID 1000, overridden by Make to the regular host user's numeric identity |
| Persistent output | Only the repository's `artifacts/` bind mount is writable |
| Build-time downloads | Allowed while building; separate from runtime network isolation |

The temporary filesystem permits execution because tests exercise executable discovery and synthetic subprocesses. Disposable certificate keys are generated locally; they are excluded from the build context, Git and published CI artifacts. Do not use generated keys or trust roots outside this synthetic testbed.

These restrictions constrain the runner but are not a sandbox escape proof. Docker daemon access, the local operator, the build inputs and host-provided image metadata remain trusted. Native execution does not inherit container boundaries. A green CI run verifies the exercised workload under its recorded configuration; it does not audit Docker or the host.

The optional Windows Sandbox template has no host-specific mappings. Generate an installation-specific file with `deployment/generate_sandbox.py --source <repo> --tools <toolchain> --output <file.wsb>`. Both mappings are read-only and networking is disabled. Generation does not establish successful Sandbox execution. Windows Home testing of that optional runner remains unavailable.
