# Independent typing transport review

Scope: diff against f6d1a9aa for observer_v4.py, wire.py, fault_proxy.py, wire_v2.py and tls_server.py.

No actionable runtime regression found. Parser decision order, malformed-input branches, result keys, exception handling, callback invocation and cleanup ordering are unchanged. TypedDicts and protocols describe existing data without validation or coercion. Casts preserve original objects and nullable lifecycle initialization remains unchanged. The TYPE_CHECKING wire import leaves runtime load_wire_module() selection intact. Socket request unions only broaden annotations; no tuple dispatch was introduced. The added Operation import has no apparent cycle (operation.py depends only on standard-library modules).

Validation: `.venv-quality/bin/python -m unittest -q pqc_model.test_proxy_characterization pqc_model.test_server_characterization pqc_model.test_wire_v2 pqc_model.test_observer_v4` passed all 20 tests. An initial pytest invocation could not run because pytest is absent in that environment; unittest is the repository tests' supported runner. No native TLS gate was changed or bypassed. These offline tests do not establish native TLS acceptance.

Residual limitation: annotations are intentionally observable through introspection, including new exported TypedDict names. Runtime equivalence here concerns transport, evidence and failure behavior, not identical module namespaces or annotation metadata.
