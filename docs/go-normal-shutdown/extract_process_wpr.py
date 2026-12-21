"""Extract process lifecycle candidates for PIDs already bound to test sockets."""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from extract_wpr import metadata

PROCESS_GUID = "{3d6fa8d0-fe05-11d0-9dda-00c04fd7ba7c}"
KEEP = {
    "ProcessId",
    "ProcessID",
    "ParentId",
    "ParentID",
    "ExitStatus",
    "UniqueProcessKey",
    "ImageFileName",
    "ProcessStartKey",
    "SessionId",
}


def number(value: str) -> int:
    return int(value, 16) if value.lower().startswith("0x") else int(value, 10)


def extract(trace: Path, paired: Path) -> dict[str, Any]:
    cases = json.loads(paired.read_text())["cases"]
    pids = {}
    for name, case in cases.items():
        found = {
            number(e["data"]["ProcessId"])
            for e in case["tcp_events"]
            if e["side"] == "client" and e["data"].get("ProcessId", "0") != "0"
        }
        found.discard(0)
        if len(found) != 1:
            raise ValueError("Client PID is missing or ambiguous for " + name)
        pid = found.pop()
        if pid in pids:
            raise ValueError("Reused client PID requires further lifetime disambiguation")
        pids[pid] = name
    result: dict[str, Any] = dict(
        method="PID candidates bound by exact-pair TCP events; verify image and lifetime before attribution",
        client_pid_to_case=pids,
        process_events=[],
    )
    # Trusted local tracerpt output from the recorded normal-request run.
    for _, event in ET.iterparse(trace, events=["end"]):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        header, data = metadata(event)
        provider = header.get("Provider", {})
        classic = header.get("EventGuid", provider.get("Guid", "")).lower() == PROCESS_GUID
        modern = provider.get("Name") == "Microsoft-Windows-Kernel-Process"
        if classic or modern:
            text = data.get("ProcessId", data.get("ProcessID", "0"))
            pid = number(text)
            if pid in pids:
                result["process_events"].append(
                    dict(
                        case=pids[pid],
                        pid=pid,
                        header=header,
                        data={k: v for k, v in data.items() if k in KEEP},
                    )
                )
        event.clear()
    return result


if __name__ == "__main__":
    result = extract(Path(sys.argv[1]), Path(sys.argv[2]))
    Path(sys.argv[3]).write_text(json.dumps(result, indent=2) + "\n")
    print("Extracted", len(result["process_events"]), "process lifecycle candidates")
