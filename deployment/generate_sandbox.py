"""Generate optional Windows Sandbox configuration with explicit host mappings.

Example (Windows): python deployment/generate_sandbox.py --source . --tools D:/TLS --output artifacts/research-offline.wsb
The source and tools directories must already exist. This generates configuration
only; it neither launches Sandbox nor installs or verifies the TLS toolchain.
Inside Sandbox the mappings are C:/ResearchSource and C:/ResearchTools; set
PQC_CURL/PQC_OPENSSL to the appropriate executables in the latter directory.
"""

import argparse
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    hosts = [args.source.resolve(), args.tools.resolve()]
    for host in hosts:
        if not host.is_dir():
            parser.error(f"host directory does not exist: {host}")
    # Parse only the fixed source-controlled sibling Sandbox template.
    tree = ET.parse(Path(__file__).with_name("research-offline.wsb"))  # noqa: S314
    mappings = ET.SubElement(tree.getroot(), "MappedFolders")
    for host, guest in zip(hosts, (r"C:\ResearchSource", r"C:\ResearchTools"), strict=False):
        mapping = ET.SubElement(mappings, "MappedFolder")
        ET.SubElement(mapping, "HostFolder").text = str(host)
        ET.SubElement(mapping, "SandboxFolder").text = guest
        ET.SubElement(mapping, "ReadOnly").text = "true"
    ET.indent(tree)
    tree.write(args.output, encoding="utf-8", xml_declaration=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
