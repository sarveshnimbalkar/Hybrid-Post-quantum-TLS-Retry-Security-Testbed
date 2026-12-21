"""Extract TCP metadata only for exact socket pairs in saved normal requests."""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

FIELDS = {
    "LocalAddress",
    "RemoteAddress",
    "LocalSockAddr",
    "RemoteSockAddr",
    "ProcessId",
    "ProcessStartKey",
    "Pid",
    "Tcb",
    "Endpoint",
    "Status",
    "Reason",
    "State",
    "NewState",
    "TcpState",
    "Compartment",
    "Injected",
    "DataLength",
    "Flags",
    "LocalPort",
    "RemotePort",
    "IsLoopback",
}


def metadata(event: ET.Element) -> tuple[dict[str, Any], dict[str, str]]:
    header: dict[str, Any] = {}
    data = {}
    for node in event.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "Provider" and not node.attrib:
            continue
        if tag in ("Provider", "TimeCreated", "Execution"):
            header[tag] = dict(node.attrib)
        elif tag in ("EventID", "Version", "Task", "Opcode"):
            header[tag] = node.text
        elif tag in ("EventGuid", "EventName"):
            header[tag] = (node.text or "").strip()
        elif tag == "Data":
            data[node.attrib.get("Name", "")] = (node.text or "").strip()
    return header, data


def extract(trace: Path, observations: Path) -> dict[str, Any]:
    pairs: dict[tuple[str, str], tuple[str, str]] = {}
    cases: dict[str, Any] = {}
    for path in sorted(observations.glob("request-*/observation.json")):
        row = json.loads(path.read_text())
        accepts = [e for e in row["events"] if e["stage"] == "tcp.accept"]
        if len(accepts) != 1:
            raise ValueError("Expected exactly one accepted socket per normal request")
        accepted = accepts[0]
        local, peer = accepted["local"], accepted["peer"]
        if local[0] != "127.0.0.1" or peer[0] != "127.0.0.1":
            raise ValueError("Only recorded IPv4 loopback pairs are supported")
        server, client = f"127.0.0.1:{local[1]}", f"127.0.0.1:{peer[1]}"
        for pair, side in (((server, client), "server"), ((client, server), "client")):
            if pair in pairs:
                raise ValueError("Ambiguous reused socket pair")
            pairs[pair] = (path.parent.name, side)
        cases[path.parent.name] = dict(
            server=server,
            client=client,
            assessment=row["assessment"],
            observer_events=row["events"],
            tcp_events=[],
        )
    if len(cases) != 12:
        raise ValueError("Expected all twelve original normal observations")
    # Trusted tracerpt output from the recorded workflow, not third-party XML.
    for _, event in ET.iterparse(trace, events=["end"]):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        header, data = metadata(event)
        if header.get("Provider", {}).get("Name") == "Microsoft-Windows-TCPIP":
            matched = set()
            for left, right in (
                ("LocalAddress", "RemoteAddress"),
                ("LocalSockAddr", "RemoteSockAddr"),
            ):
                pair = (data.get(left, ""), data.get(right, ""))
                if pair in pairs:
                    matched.add(pairs[pair])
            if len(matched) > 1:
                raise ValueError("Conflicting address pairs within one event")
            if matched:
                case, side = matched.pop()
                cases[case]["tcp_events"].append(
                    dict(
                        side=side,
                        header=header,
                        data={k: v for k, v in data.items() if k in FIELDS},
                    )
                )
        event.clear()
    return dict(
        method="exact complete loopback address-and-port pair; no PID-only or Tcb-only attribution",
        order="original ETL decode order; inspect event timestamps before inferring temporal order",
        cases=cases,
    )


if __name__ == "__main__":
    result = extract(Path(sys.argv[1]), Path(sys.argv[2]))
    Path(sys.argv[3]).write_text(json.dumps(result, indent=2) + "\n")
    print(
        "Extracted",
        sum(len(c["tcp_events"]) for c in result["cases"].values()),
        "paired TCP events",
    )
