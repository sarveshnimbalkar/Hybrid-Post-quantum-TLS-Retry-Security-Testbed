# Runtime/API Vulture review

Scope: baseline ca33f1dd candidates; read-only production review. No network, raw artifacts, or native TLS sessions used.

| Candidate / exact source anchor | Evidence and disposition |
| --- | --- |
| `pqc_model/fixture_pin_v4.py:107 server_runtime` | Repository Python symbol search finds only definition. Nevertheless this is a public callable documented as a serializable preregistration field; absence of internal calls does not establish absence of external callers. It checks fingerprint stability and exposes runtime metadata. Keep under API freeze; deletion removes observable API. |
| `pqc_model/fixtures_v1.py:541 primary_server` | Repository Python symbol search finds only assignment. Alias points to the existing server, also stored in `servers["primary"]` at line 542. No internal reader proven; external attribute access/introspection still observable. Keep under freeze. |
| `pqc_model/runtime_v2.py:65-68`, `pqc_model/tls_server.py:62-65` SSLContext properties | `minimum_version`/`maximum_version` are actual SSLContext property descriptors; `num_tickets` is a native getset descriptor. Assignment invokes setters and changes negotiated protocol bounds/session-ticket behavior. These are writes with effects, not dead Python attributes. Keep. Same reasoning applies to TLS-bound assignments in `test_plaintext_framing.py:98`, `test_plaintext_v1.py:45`, `test_runtime_v2.py:87`; removing test configuration changes test semantics. |
| `pqc_model/tls_server.py:183 handle_error`, `:184 client_address` | BaseServer invokes `self.handle_error(request, client_address)` from `_handle_request_noblock`. Override records handler errors and capture incompleteness. Second parameter is required by callback shape even though body does not read it. Deletion breaks positional dispatch; rename changes keyword-call/introspection API. Keep both. |
| `pqc_model/tls_server.py:349 protocol_version` | BaseHTTPRequestHandler reads this for parsing/keepalive and response status line. Deleting falls back to HTTP/1.0 and changes wire behavior. Keep. |
| `pqc_model/tls_server.py:351 do_POST` | HTTP method dispatch constructs method name then uses `getattr(self, mname)`. Keep or POST behavior disappears. |
| `pqc_model/tls_server.py:364,388,400 close_connection` | BaseHTTPRequestHandler.handle loops while this attribute is false. Writes terminate processing after error/response; keep. |
| `pqc_model/tls_server.py:402 log_message` | Base log_request dispatches to self.log_message. Empty override intentionally suppresses logging; deletion restores stderr output. Keep. |
| `pqc_model/test_client_characterization.py:22 TransferCharacterization`, `test_milestone1.py:120 LiveTLSControls`, `test_proxy_characterization.py:67 ProxyCharacterization`, `test_server_characterization.py:47 ServerCharacterization` | unittest discovers module attributes that are TestCase subclasses. No explicit class reference is necessary. Removing classes removes discovered tests. Keep. |
| `pqc_model/test_suite_gate.py:99 runTest` | Local Sample() is explicitly put in TestSuite at line 102. TestCase defaults methodName to runTest, later resolves that method dynamically. Removing/renaming breaks outcome tests. Keep. |
| `scripts/guard_control.py:81 traceback` | Context manager exit protocol passes exception type/value/traceback. Argument is intentionally unread while cleanup runs and False preserves propagation. Removing parameter breaks with-statement exit. Renaming preserves ordinary positional protocol but alters keyword and introspection API; no freeze-safe reason to rename. Keep. |

## Local framework verification

Used `.venv-quality/bin/python` with inspect (no TLS). Interpreter stdlib root: `.setup/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/` relative to workspace parent.

* `http/server.py:427`: dynamic method lookup; `:317,370,375` protocol reads; `:521` protocol status line; `:557` logging callback; `:441` connection loop.
* `socketserver.py:319`: error callback positional dispatch.
* `unittest/loader.py:126-129`: attribute enumeration and TestCase subclass discovery.
* `unittest/case.py:393,402,601`: default runTest and dynamic test method resolution.
* `inspect.getattr_static(ssl.SSLContext, ...)` confirmed property/property/getset_descriptor for minimum_version/maximum_version/num_tickets.

No production deletion or signature change recommended. The two internally unreferenced public surfaces warrant documentation/allowlisting, not deletion under behavior freeze. No test suites were run; conclusions rely on narrow source inspection and actual local framework descriptor/source probes.

## Independent docs-only checker review

Reviewed `check.py` and `triage.json`; ran `.venv-quality/bin/python docs/vulture-triage-2026-12-19/check.py --self-test`: passed, 63 observed/63 reviewed, raw Vulture status 3, no unknown/missing/stale/unreviewed rows. Every candidate file is included in the 25-entry hash map; pyproject.toml is included. Scan paths cover pqc_model/scripts/analysis/contrib/deployment.

No broad name suppression: identity includes file, line, kind, symbol and confidence; Counter subtraction detects duplicates as well as additions/removals. Exact parser rejects unexpected nonempty lines. Pending disposition, missing review fields, source drift and tool drift reject acceptance. Self-tests exercise each stated control, including same-name finding at a new location. No production behavior edits.

Limits: ledger is trusted review configuration, not an independently authenticated artifact. The checker requires nonempty review/category/reason strings but does not verify linked review files exist or substantiate their content, nor schema-validate that every future ledger candidate file has a hash. Current ledger satisfies file-hash coverage as independently checked. Raw warnings are captured rather than printed by this checker; counts and raw exit status are reported, and Vulture configuration is unchanged. These are audit-boundary/documentation limits, not a broad suppression or false acceptance found for the current ledger.

Incremental re-review: `check.py:60-64` now requires hashes for every candidate file and pyproject.toml; `:94-97` adds an unbound-candidate negative control; `:115` rejects missing review files before execution. Re-ran self-test successfully (63/63, raw status 3, empty unbound_sources). These changes resolve the previously recorded hash-coverage and review-file-existence limits. Ledger authenticity and substantive review quality remain human audit responsibilities. The printed controls summary omits the pending/unbound labels, although both controls execute; cosmetic only.
