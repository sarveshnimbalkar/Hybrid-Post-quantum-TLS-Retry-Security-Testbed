# Local services and capture fixtures

[fixtures_v1.py](../../pqc_model/fixtures_v1.py) creates disposable local TLS services, certificates, operation identity, live registry and one-use route capabilities. `FixtureAllocation` owns one attempt. `OperationServices` retains authorized target listeners across attempts while `begin(ordinal, endpoint_id="primary", fault=None)` creates a fresh relay/mapping and `end_attempt()` stops accepted-session workers and finalizes capture. `close()` tears down all services; cleanup failure prevents safe continuation.

`config(groups=None)` returns `AttemptConfigV1`; `collect_bundle(allocation, raw_client, requested_groups, planned_ns)` normalizes client, server and wire data after attempt cleanup. It records binary versions/hashes, Python/OpenSSL versions, source hashes and available artifacts. Private certificate key files are excluded from its artifact manifest, although disposable keys remain in the local setup directory.

Configured container metadata is copied once into `container-image.raw.json` in
the unique output directory and retained in the artifact manifest. Missing client
logs have null paths and unavailable entries; write-failed partial files retain
their measured hash, partial state and diagnostic reason. These states survive
later attempts. Parsed client metadata remains in the raw client-result JSON.

`run_fixture(output, *, allow_classical=False, classical_only=False, curl=CURL, openssl=OPENSSL)` runs one real attempt into a new directory and persists `evidence.json` and `verdict.json`. Setup/normalization errors preserve available snapshots in `fixture-error.json` and raise. They do not become PASS. `load_wire_module()` loads the historical [pqc_wire.py](../../topic-selection/pqc_wire.py) observer without editing it.

Before enumerating the artifact manifest, `collect_bundle` atomically writes
`relay-<ordinal>.raw.json` with full relay observations and reset-close outcomes.
Extra producer fields are retained there while the normalized wire schema stays
fixed. Each ordinal has its own capture file and hash in the final manifest.

Tool discovery honors `PQC_CURL` and `PQC_OPENSSL`, then executable candidates on the host (with an MSYS curl preference on Windows). Set these environment variables before starting Python when discovery is unsuitable. The selected Python TLS server and OpenSSL-backed curl must support the configured groups; finding an executable does not establish capability. The callable also accepts explicit binary paths. Certificate generation invokes OpenSSL and creates a one-day RSA local CA and localhost leaf with no OS trust-store installation. All sockets bind literal loopback and dynamic ports.

From the repository root:

```powershell
python -m pqc_model.fixtures_v1
python -m pqc_model.fixtures_v1 --allow-classical --classical-only-server
python -m unittest pqc_model.test_plaintext_v1 -v
```

The CLI creates a unique `pqc_model/runs/v1-<uuid>` directory and returns zero only for safety PASS. Compatibility must be chosen before operation creation. [authorized_backups.v1.json](../../pqc_model/config/authorized_backups.v1.json) is only a role template: current fixtures generate live primary/backup endpoints using localhost certificates rather than treating template hostnames as deployable services. See [transport](../transport/README.md), [controller](../controller/README.md) and [recovery](../../pqc_model/docs/recovery/README.md).
