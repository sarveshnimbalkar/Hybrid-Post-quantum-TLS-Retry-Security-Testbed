"""Offline upstream passive-parser adapter for lossless relay TLS byte streams.

The pcap is DERIVED: IP/TCP headers, sequence numbers, packetization and timestamps
are synthetic. It is not a packet capture or evidence of peer receipt or timing.
No project classifier output is used to construct analyzer inputs.
"""

import argparse
import base64
import hashlib
import importlib.metadata
import json
import struct
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

BOUNDARY = "relay_received_before_fault_forwarding"
REVIEWED_CODE = {
    "parsers/passive/observe_pcap.py": "05bd30257d3650bfb20c68c96d6adff6e0cb839c692533cfff804942c81832ce",
    "parsers/common.py": "93a40a02d985fe46398867bdb892dc5817b5a7beb74a9f1e1e9a5462a4bc7384",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    # Preserve the reference formatter and its exact byte representation.
    total: int = sum(struct.unpack("!%dH" % (len(data) // 2), data))  # noqa: UP031
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return (~total) & 65535


def derived_pcap(client: bytes, server: bytes) -> bytes:
    """Synthetic raw-IP classic pcap; retain exact bytes separately by direction."""
    out = bytearray(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 101))
    counter = 0
    for reverse, stream in enumerate((client, server)):
        src, dst = (b"\x7f\0\0\x02", b"\x7f\0\0\x01")
        sport, dport = 40000, 8443
        if reverse:
            src, dst, sport, dport = dst, src, dport, sport
        for offset in range(0, len(stream), 32000):
            data = stream[offset : offset + 32000]
            tcp = struct.pack("!HHIIBBHHH", sport, dport, offset + 1, 0, 0x50, 0x18, 65535, 0, 0)
            pseudo = src + dst + struct.pack("!BBH", 0, 6, len(tcp) + len(data))
            tcp = tcp[:16] + struct.pack("!H", checksum(pseudo + tcp + data)) + tcp[18:]
            ip = struct.pack(
                "!BBHHHBBH4s4s", 0x45, 0, 40 + len(data), counter, 0, 64, 6, 0, src, dst
            )
            ip = ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:]
            packet = ip + tcp + data
            out.extend(
                struct.pack(
                    "<IIII",
                    1700000000 + counter // 1000000,
                    counter % 1000000,
                    len(packet),
                    len(packet),
                )
            )
            out.extend(packet)
            counter += 1
    return bytes(out)


def recover_derived_pcap(raw: bytes) -> tuple[bytes, ...]:
    """Separate decoder used to verify lossless encapsulation before execution."""
    if len(raw) < 24 or struct.unpack("<IHHIIII", raw[:24]) != (0xA1B2C3D4, 2, 4, 0, 0, 65535, 101):
        raise ValueError("unexpected derived pcap header")
    directions = [bytearray(), bytearray()]
    offset = 24
    while offset < len(raw):
        if len(raw) - offset < 16:
            raise ValueError("truncated packet header")
        _, _, length, original = struct.unpack("<IIII", raw[offset : offset + 16])
        offset += 16
        packet = raw[offset : offset + length]
        offset += length
        if length != original or len(packet) != length or length < 40:
            raise ValueError("truncated packet")
        if packet[0] != 0x45 or packet[9] != 6 or checksum(packet[:20]):
            raise ValueError("invalid derived IP header")
        sport, dport, seq = struct.unpack("!HHI", packet[20:28])
        if (sport, dport) not in ((40000, 8443), (8443, 40000)):
            raise ValueError("unexpected derived ports")
        reverse = int(sport == 8443)
        data = packet[40:]
        pseudo = packet[12:20] + struct.pack("!BBH", 0, 6, len(packet) - 20)
        if checksum(pseudo + packet[20:]) or seq != len(directions[reverse]) + 1:
            raise ValueError("corrupt or reordered derived TCP payload")
        directions[reverse].extend(data)
    return tuple(bytes(item) for item in directions)


def execute(
    reference: Path | str, inputs: Iterable[Path | str], output: Path | str
) -> dict[str, Any]:
    """Invoke only the previously reviewed upstream passive parser, offline."""
    import jsonschema  # type: ignore[import-untyped]  # Optional reviewed adapter dependency has no stubs.

    reference = Path(reference).resolve()
    output = Path(output).resolve()
    inputs = list(inputs)
    if not inputs:
        raise ValueError("no source evidence files")
    for relative, digest in REVIEWED_CODE.items():
        if sha((reference / relative).read_bytes()) != digest:
            raise ValueError("upstream code differs from reviewed version: " + relative)
    output.mkdir(parents=True, exist_ok=False)
    parser = reference / "parsers/passive/observe_pcap.py"
    source_paths = [
        parser,
        reference / "parsers/common.py",
        reference / "schema/observation.schema.json",
    ]
    source_paths += sorted((reference / "registry").glob("*.yaml"))
    fingerprints = {p.relative_to(reference).as_posix(): sha(p.read_bytes()) for p in source_paths}
    # Run local Git or the digest-reviewed parser with arguments and no shell.
    git = subprocess.run(  # noqa: S603
        # Git is an intentional PATH dependency; arguments run without a shell.
        ["git", "-C", str(reference), "rev-parse", "HEAD"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    schema = json.loads((reference / "schema/observation.schema.json").read_text())
    rows: list[dict[str, Any]] = []
    for source_index, source in enumerate(inputs):
        source = Path(source).resolve()
        evidence_bytes = source.read_bytes()
        envelope = json.loads(evidence_bytes)
        for connection_index, connection in enumerate(envelope["wire"]["observations"]):
            row: dict[str, Any] = dict(
                evidence_path=str(source),
                evidence_sha256=sha(evidence_bytes),
                connection_id=connection["connection_id"],
                input_boundary=BOUNDARY,
                status="not_run",
            )
            rows.append(row)
            folder = output / f"{source_index:03d}-{connection_index:03d}"
            folder.mkdir()
            try:
                trace = connection["wire_trace"]
                if trace["boundary"] != BOUNDARY or trace["errors"]:
                    raise ValueError("missing, truncated, or incompatible relay trace")
                client = base64.b64decode(trace["client_b64"], validate=True)
                server = base64.b64decode(trace["server_b64"], validate=True)
                if not client and not server:
                    raise ValueError("empty trace: upstream parser requires at least one packet")
                pcap = derived_pcap(client, server)
                if recover_derived_pcap(pcap) != (client, server):
                    raise ValueError("derived encapsulation not lossless")
                (folder / "derived.pcap").write_bytes(pcap)
                scenario = dict(
                    scenario_id=f"derived-{source_index}-{connection_index}",
                    target=dict(hostname="127.0.0.1", port=8443, transport="tcp"),
                    client_profiles=[dict(client_profile_id="relay-trace-no-config-inference")],
                )
                write(folder / "scenario.json", scenario)
                manifest = dict(
                    run_id=folder.name,
                    scenario_path=str(folder / "scenario.json"),
                    artifacts=dict(pcap=str(folder / "derived.pcap")),
                    hashes=dict(pcap_sha256=sha(pcap)),
                )
                write(folder / "manifest.json", manifest)
                row.update(
                    client_sha256=sha(client),
                    server_sha256=sha(server),
                    client_bytes=len(client),
                    server_bytes=len(server),
                    pcap_sha256=sha(pcap),
                    lossless_roundtrip=True,
                    manifest_path=str(folder / "manifest.json"),
                )
                command = [sys.executable, str(parser), str(folder / "manifest.json")]
                # Run local Git or the digest-reviewed parser with arguments and no shell.
                completed = subprocess.run(  # noqa: S603
                    command, cwd=reference, capture_output=True, text=True, timeout=30
                )
                (folder / "stdout.txt").write_text(completed.stdout, encoding="utf8")
                (folder / "stderr.txt").write_text(completed.stderr, encoding="utf8")
                row.update(
                    command=command,
                    returncode=completed.returncode,
                    stdout_sha256=sha(completed.stdout.encode()),
                    stderr_sha256=sha(completed.stderr.encode()),
                )
                if completed.returncode:
                    row.update(status="parser_failed", error=completed.stderr)
                    continue
                observation = json.loads(completed.stdout)
                jsonschema.Draft202012Validator(
                    schema, format_checker=jsonschema.FormatChecker()
                ).validate(observation)
                write(folder / "observation.json", observation)
                row.update(
                    status="parsed_schema_valid",
                    parser_version=observation["parser_version"],
                    registry_version=observation["registry_version"],
                    raw_fields=observation["raw_fields"],
                    completeness_flags=observation["completeness_flags"],
                )
            except Exception as error:
                row.update(status="adapter_or_validation_failed", error=repr(error))
            finally:
                write(folder / "adapter.json", row)
    if any(sha((reference / p).read_bytes()) != digest for p, digest in fingerprints.items()):
        raise ValueError("reference source changed during run")
    report = dict(
        scope="offline passive extraction only; not paper replication or policy scoring",
        reference_root=str(reference),
        reference_commit=git.stdout.strip(),
        source_sha256=fingerprints,
        python=sys.version,
        dependencies={name: importlib.metadata.version(name) for name in ("PyYAML", "jsonschema")},
        synthetic_fields=[
            "IP/TCP headers",
            "TCP sequence numbers",
            "packetization",
            "cross-direction ordering",
            "timestamps",
        ],
        lossless_fields=["client TLS byte stream", "server TLS byte stream"],
        rows=rows,
    )
    write(output / "report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = execute(args.reference, sorted(args.input_root.rglob("evidence.json")), args.output)
    print(
        json.dumps(
            dict(
                connections=len(report["rows"]),
                statuses={
                    s: sum(r["status"] == s for r in report["rows"])
                    for s in sorted({r["status"] for r in report["rows"]})
                },
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
