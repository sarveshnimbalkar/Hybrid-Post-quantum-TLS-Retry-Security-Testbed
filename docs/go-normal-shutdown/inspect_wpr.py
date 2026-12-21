"""Offline schema inventory; samples are diagnostic, never socket correlation."""

import collections
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

path = Path(sys.argv[1])
counts: collections.Counter[str] = collections.Counter()
fields: collections.defaultdict[str, set[str]] = collections.defaultdict(set)
samples: dict[str, dict[str, str | None]] = {}
loss = []
# Input is trusted local tracerpt output from this repository's recorded run;
# no third-party XML or external entity/network resolution is needed.
for _, event in ET.iterparse(path, events=["end"]):  # noqa: S314
    if event.tag.rsplit("}", 1)[-1] != "Event":
        continue
    provider = ""
    ident = ""
    opcode = ""
    data = {}
    for node in event.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "Provider" and node.attrib:
            provider = node.attrib.get("Name") or node.attrib.get("Guid", "")
        elif tag == "EventID":
            ident = node.text or ""
        elif tag == "Opcode":
            opcode = node.text or ""
        elif tag == "Data":
            data[node.attrib.get("Name", "")] = node.text
    key = f"{provider}:{ident}:{opcode}"
    counts[key] += 1
    if any(s in provider.lower() for s in ("tcp", "network", "winsock", "9a280ac0")):
        fields[key].update(data)
        samples.setdefault(
            key,
            {
                k: v
                for k, v in data.items()
                if any(
                    word in k.lower()
                    for word in (
                        "addr",
                        "port",
                        "tcb",
                        "endpoint",
                        "status",
                        "reason",
                        "pid",
                        "conn",
                    )
                )
            },
        )
    lost = {k: v for k, v in data.items() if "lost" in k.lower()}
    if lost:
        loss.append(lost)
    event.clear()
result = {
    "event_counts": dict(counts),
    "network_field_names": {k: sorted(v) for k, v in fields.items()},
    "loss_metadata": loss,
    "network_schema_samples": samples,
}
Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n")
print("Inventoried", sum(counts.values()), "events across", len(counts), "event kinds")
