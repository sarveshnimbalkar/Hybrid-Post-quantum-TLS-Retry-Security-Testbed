# Phase 4 independent wire observer

`pqc_model.observer_v4.parse_connection(client_bytes, server_bytes)` observes
ordered, reassembled TCP bytes for one connection. Inputs contain complete TLS
records, including their five-byte record headers. It returns a JSON-compatible
dictionary:

```json
{"observer":"scapy-2.6.1","status":"observed","client_hellos":[{"supported_groups":[4588,29],"key_share_groups":[4588]}],"server_hellos":[{"selected_group":4588,"hrr":false}],"hrr":false,"selected_group":4588,"errors":[]}
```

Groups remain numeric, including 4588 and 29; unknown numeric group values are
preserved. ClientHello entries retain direction order, including both hellos
when HRR occurs. An HRR's requested group is a separate server entry and never
sets the final `selected_group`. Missing final ServerHello, missing ClientHello,
incomplete HRR exchange, duplicate uncorrelated hellos, malformed framing or
extension lengths, and unavailable/wrong Scapy version yield `status: unknown`
with errors. Earlier successfully parsed observations can remain in that result.
`observed` is a parsing outcome, not a policy PASS or proof of handshake,
authentication, retry linkage, or application delivery.

The repeat driver base64-decodes each observation's
`wire_trace.client_b64` and `wire_trace.server_b64`, then binds the parsed result
to that observation's connection identity. Trace-limit errors force an unknown
parse status. The comparison separately checks the envelope's global wire/server
completeness and connection-local relay closure; there is no per-wire `complete`
field. The parser cannot infer capture completeness when a stream ends exactly
on a record boundary. This API does not correlate connections or inspect
application plaintext. Capture is at the relay-received boundary before fault
forwarding, including bytes subsequently withheld from the destination peer;
peer delivery and original network packetization cannot be inferred from it.

Only record deframing and handshake-message reassembly are manual. Actual hello
and extension decoding uses Scapy's `TLS13ClientHello`, `TLS13ServerHello`,
`TLS_Ext_SupportedGroups`, and the CH/SH/HRR key-share classes. No project wire
parser, evidence evaluator, or policy classifier is imported. Direction inputs
are capped at 2 MiB each and records at 18,432 bytes. This is offline parsing;
no interfaces, packet sockets, Npcap, sniffing, firewall changes, or public
network experiments are required. On this Windows interpreter Scapy reports
that no libpcap provider is available; the offline decoder tests still pass.

## Dependency and reproduction

Pinned dependency: Scapy 2.6.1, wheel `scapy-2.6.1-py3-none-any.whl`, SHA-256
`88a998572049b511a1f3e44f4aa7c62dd39c6ea2aa1bb58434f503956641789d`.
The wheel and expected hash were obtained from [official PyPI release metadata](https://pypi.org/pypi/scapy/2.6.1/json);
download bytes were checked against that hash before extraction. Files were
extracted only into ignored `artifacts/python-v4`; system Python packages were
unchanged. `requirements-phase4.txt` records the hash for a normal pip environment:

```text
python -m pip install --require-hashes --no-deps --target artifacts/python-v4 -r requirements-phase4.txt
python -m unittest pqc_model.test_observer_v4
```

The module resolves this optional dependency directory relative to the checkout,
with no user-specific absolute import path. Callers may also inject an isolated
dependency directory in `sys.path`. The parser requires version 2.6.1.
The installed wheel's class fields were inspected directly; the [Scapy TLS
handshake API](https://scapy.readthedocs.io/en/latest/api/scapy.layers.tls.handshake.html)
documents these message classes, but its moving latest version is not the pin.

## Verification scope

Seven focused unit tests pass on the MSYS2 Python interpreter. They build TLS
fixtures independently from literal lengths and fields; no production serializer
generates expected bytes. Coverage includes 4588/29, first and second CH,
HRR versus final SH, handshake fragmentation across records, missing/truncated
captures, malformed hello/extension lengths, ambiguous hello sequences and the
input cap. A test initially changed a valid group byte rather than a length;
that fixture was corrected to mutate actual length offsets before acceptance.
These are parser tests, not real-stack wire campaign results. The parent phase
runner owns live loopback verification and full regression results.

During component verification, `python -m unittest discover -s pqc_model -t .`
passed 296 tests in 87.506 seconds (zero skipped tests reported). Other phase
components were being edited concurrently; this records that observed checkout
run and does not claim their final state was reviewed here. The focused observer
suite was repeated after the final test assertions and passed all seven tests.
