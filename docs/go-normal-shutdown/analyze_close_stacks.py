"""Resolve only exact-pair, stack-correlated PCs inside the retained Go image."""

import argparse
import hashlib
import json
import os
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath
from typing import Any

from check_wpr import timestamp_ns
from extract_wpr import FIELDS, metadata


def pe_image(path: Path) -> dict[str, int]:
    with path.open("rb") as stream:
        dos = stream.read(64)
        if len(dos) != 64 or dos[:2] != b"MZ":
            raise ValueError("Expected retained PE executable")
        stream.seek(struct.unpack_from("<I", dos, 60)[0])
        header = stream.read(256)
    if len(header) != 256 or header[:4] != b"PE\0\0":
        raise ValueError("Invalid PE header")
    if struct.unpack_from("<H", header, 24)[0] != 0x20B:
        raise ValueError("Expected PE32+ image")
    return dict(
        preferred_base=struct.unpack_from("<Q", header, 48)[0],
        size=struct.unpack_from("<I", header, 80)[0],
    )


def stack_info(event: ET.Element) -> dict[str, Any]:
    nodes = [n for n in event.iter() if n.tag.rsplit("}", 1)[-1] == "Stack"]
    if not nodes:
        return dict(match_id=None, pcs=[])
    if len(nodes) != 1:
        raise ValueError("Ambiguous multiple stack records")
    values = list(nodes[0])
    (match,) = [n.text for n in values if n.tag.rsplit("}", 1)[-1] == "MatchId"]
    if match is None:
        raise ValueError("Missing stack match identifier")
    return dict(
        match_id=hex(int(match, 0)),
        pcs=[
            hex(int(n.text, 0))
            for n in values
            if n.tag.rsplit("}", 1)[-1] == "Address" and n.text is not None
        ],
    )


def stack_key(header: dict[str, Any], stack: dict[str, Any]) -> tuple[int, int, int] | None:
    match = stack["match_id"]
    if match is None or int(match, 0) == 0:
        return None  # Zero identifies a combined stack, never a joinable fragment.
    execution = header["Execution"]
    return int(match, 0), int(execution["ProcessID"]), int(execution["ThreadID"])


def case_pairs(folder: Path) -> tuple[dict[tuple[str, str], str], dict[str, Any]]:
    pairs = {}
    cases = {}
    for path in sorted(folder.glob("request-*/observation.json")):
        row = json.loads(path.read_text())
        (accept,) = [e for e in row["events"] if e["stage"] == "tcp.accept"]
        if accept["local"][0] != "127.0.0.1" or accept["peer"][0] != "127.0.0.1":
            raise ValueError("Expected exact IPv4 loopback pair")
        client, server = f"127.0.0.1:{accept['peer'][1]}", f"127.0.0.1:{accept['local'][1]}"
        (attempt,) = json.loads((path.parent / "stdout.bin").read_bytes())["attempts"]
        (connection,) = attempt["connections"]
        if (connection["local_address"], connection["remote_address"]) != (client, server):
            raise ValueError("Client and accepted socket pair differ")
        if (client, server) in pairs:
            raise ValueError("Reused pair is ambiguous")
        pairs[client, server] = path.parent.name
        cases[path.parent.name] = row["assessment"]
    if len(cases) != 12:
        raise ValueError("Incomplete twelve-request population")
    return pairs, cases


def read_trace(
    path: Path, pairs: dict[tuple[str, str], str], tail: tuple[str, ...]
) -> dict[str, Any]:
    result: dict[str, Any] = dict(events=[], images=[], users={}, loss=[], accepts=[])
    # Trusted local tracerpt output from the declared normal-request workflow.
    for _, event in ET.iterparse(path, events=["end"]):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        header, data = metadata(event)
        provider = header.get("Provider", {}).get("Name")
        reverse = (data.get("RemoteAddress", ""), data.get("LocalAddress", ""))
        if (
            provider == "Microsoft-Windows-TCPIP"
            and header.get("EventID") == "1017"
            and reverse in pairs
        ):
            result["accepts"].append(
                dict(
                    case=pairs[reverse],
                    header=header,
                    data={k: v for k, v in data.items() if k in FIELDS},
                )
            )
        if provider == "Microsoft-Windows-TCPIP" and header.get("EventID") in {
            "1038",
            "1039",
            "1042",
            "1043",
            "1044",
            "1479",
        }:
            pair = (
                data.get("LocalAddress", data.get("LocalSockAddr", "")),
                data.get("RemoteAddress", data.get("RemoteSockAddr", "")),
            )
            if pair in pairs:
                result["events"].append(
                    dict(
                        case=pairs[pair],
                        header=header,
                        data={k: v for k, v in data.items() if k in FIELDS},
                        stack=stack_info(event),
                    )
                )
        if provider == "Microsoft-Windows-Kernel-EventTracing" and header.get("EventID") == "18":
            stack = stack_info(event)
            key = stack_key(header, stack)
            if key is not None:
                if key in result["users"]:
                    raise ValueError("Ambiguous duplicate user-stack key")
                result["users"][key] = dict(header=header, stack=stack)
        filename = tuple(p.lower() for p in PureWindowsPath(data.get("FileName", "")).parts[-2:])
        if filename == tail and header.get("Opcode") in {"Load", "UnLoad"}:
            result["images"].append(dict(header=header, data=data))
        lost = {k: v for k, v in data.items() if k in {"EventsLost", "BuffersLost"}}
        if lost:
            result["loss"].append(lost)
        event.clear()
    return result


def image_window(
    pid: str, rows: list[dict[str, Any]], pe: dict[str, int], stamp: int
) -> dict[str, Any] | None:
    selected = [row for row in rows if row["data"]["ProcessId"] == pid]
    if not selected:
        return None
    (load,) = [row for row in selected if row["header"]["Opcode"] == "Load"]
    (unload,) = [row for row in selected if row["header"]["Opcode"] == "UnLoad"]
    if (
        load["data"]["ImageBase"] != unload["data"]["ImageBase"]
        or int(load["data"]["ImageSize"], 0) != pe["size"]
    ):
        raise ValueError("Retained image and loader metadata disagree")
    begin = timestamp_ns(load["header"]["TimeCreated"]["SystemTime"])
    end = timestamp_ns(unload["header"]["TimeCreated"]["SystemTime"])
    if not begin <= stamp <= end:
        raise ValueError("Close event lies outside executable load lifetime")
    return dict(load=load, unload=unload)


def normalize_pc(pc: int, actual_base: int, pe: dict[str, int]) -> int | None:
    if actual_base <= pc < actual_base + pe["size"]:
        return pc - actual_base + pe["preferred_base"]
    return None


def attach_frames(trace: dict[str, Any], pe: dict[str, int]) -> list[int]:
    addresses = set()
    for event in trace["events"]:
        header = event["header"]
        window = image_window(
            header["Execution"]["ProcessID"],
            trace["images"],
            pe,
            timestamp_ns(header["TimeCreated"]["SystemTime"]),
        )
        event["image_window"] = window
        fragment = trace["users"].get(stack_key(header, event["stack"]))
        event["user_fragment"] = fragment
        pcs = list(event["stack"]["pcs"])
        if fragment is not None:
            pcs.extend(fragment["stack"]["pcs"])
        mapped = []
        if window is not None:
            base = int(window["load"]["data"]["ImageBase"], 0)
            for value in pcs:
                pc = normalize_pc(int(value, 0), base, pe)
                if pc is not None:
                    mapped.append(hex(pc))
                    addresses.add(pc)
        event["normalized_go_pcs"] = mapped
    return sorted(addresses)


def server_records(path: Path, pid: int) -> dict[str, Any]:
    result: dict[str, Any] = dict(images=[], processes=[])
    # Trusted tracerpt metadata, filtered to the independently bound endpoint PID.
    for _, event in ET.iterparse(path, events=["end"]):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        header, data = metadata(event)
        text = data.get("ProcessId", "0")
        if int(text, 0) == pid:
            if header.get("EventName") == "Image" and header.get("Opcode") in {"Load", "UnLoad"}:
                result["images"].append(dict(header=header, data=data))
            if header.get("EventName") == "Process" and header.get("Opcode") in {"Start", "End"}:
                keep = {"ProcessId", "ParentId", "ImageFileName", "ExitStatus", "UniqueProcessKey"}
                result["processes"].append(
                    dict(header=header, data={k: v for k, v in data.items() if k in keep})
                )
        event.clear()
    return result


def module_windows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = row["data"]["FileName"], row["data"]["ImageBase"]
        groups.setdefault(key, []).append(row)
    windows = []
    for (name, base), events in groups.items():
        active = None
        for row in sorted(
            events, key=lambda e: timestamp_ns(e["header"]["TimeCreated"]["SystemTime"])
        ):
            if row["header"]["Opcode"] == "Load":
                if active is not None:
                    raise ValueError("Overlapping loads of the same module")
                active = row
            else:
                if active is None:
                    raise ValueError("Unmatched module unload")
                extent = min(int(active["data"]["ImageSize"], 0), int(row["data"]["ImageSize"], 0))
                if extent <= 0:
                    raise ValueError("Invalid reported module extent")
                windows.append(
                    dict(
                        filename=name,
                        base=base,
                        size=hex(extent),
                        range_policy="intersection of reported load and unload extents",
                        load=active,
                        unload=row,
                    )
                )
                active = None
        if active is not None:
            raise ValueError("Module unload metadata missing")
    return windows


def modules_for_stack(
    stack: dict[str, Any], stamp: int, windows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    frames = []
    for address in stack["pcs"]:
        pc = int(address, 0)
        candidates = [
            w
            for w in windows
            if int(w["base"], 0) <= pc < int(w["base"], 0) + int(w["size"], 0)
            and timestamp_ns(w["load"]["header"]["TimeCreated"]["SystemTime"])
            <= stamp
            <= timestamp_ns(w["unload"]["header"]["TimeCreated"]["SystemTime"])
        ]
        if len(candidates) > 1:
            raise ValueError("Ambiguous overlapping module lifetime")
        frames.append(dict(pc=address, module=candidates[0]["filename"] if candidates else None))
    return frames


def attach_server(trace: dict[str, Any], path: Path, cases: dict[str, Any]) -> dict[str, Any]:
    accepted = trace["accepts"]
    if len(accepted) != 12 or {a["case"] for a in accepted} != set(cases):
        raise ValueError("Incomplete endpoint accept attribution")
    pids = {int(a["data"]["ProcessId"], 0) for a in accepted}
    if len(pids) != 1:
        raise ValueError("Ambiguous endpoint process")
    pid = pids.pop()
    records = server_records(path, pid)
    (start,) = [e for e in records["processes"] if e["header"]["Opcode"] == "Start"]
    (end,) = [e for e in records["processes"] if e["header"]["Opcode"] == "End"]
    if (
        start["data"]["ImageFileName"] != "python.exe"
        or start["data"]["UniqueProcessKey"] != end["data"]["UniqueProcessKey"]
    ):
        raise ValueError("Endpoint Python process lifetime is unverified")
    windows = module_windows(records["images"])
    for event in trace["events"]:
        if (
            int(event["header"]["Execution"]["ProcessID"]) == pid
            and event["user_fragment"] is not None
        ):
            stamp = timestamp_ns(event["user_fragment"]["header"]["TimeCreated"]["SystemTime"])
            if (
                not timestamp_ns(start["header"]["TimeCreated"]["SystemTime"])
                <= stamp
                <= timestamp_ns(end["header"]["TimeCreated"]["SystemTime"])
            ):
                raise ValueError("Stack outside endpoint process lifetime")
            event["server_module_frames"] = modules_for_stack(
                event["user_fragment"]["stack"], stamp, windows
            )
    return dict(pid=pid, accepts=accepted, process_start=start, process_end=end, modules=windows)


def symbolize(go: Path, binary: Path, addresses: list[int]) -> dict[str, Any]:
    env = dict(os.environ, GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off")
    version = subprocess.run(  # noqa: S603 -- explicit trusted SDK path, argv array, no shell
        [str(go), "version"], env=env, capture_output=True, text=True, timeout=30, check=True
    ).stdout.strip()
    if version.split()[2] != "go1.27.4":
        raise ValueError("Expected pinned Go 1.27.4 resolver")
    if not addresses:
        return dict(toolchain=version, symbols={})
    output = subprocess.run(  # noqa: S603 -- offline reader; the retained executable is not run
        [str(go), "tool", "addr2line", str(binary)],
        input="\n".join(hex(pc) for pc in addresses) + "\n",
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    ).stdout.splitlines()
    if len(output) != 2 * len(addresses):
        raise ValueError("Unexpected Go symbol resolver output")
    return dict(
        toolchain=version,
        symbols={
            hex(pc): dict(function=output[2 * i], location=output[2 * i + 1])
            for i, pc in enumerate(addresses)
        },
    )


def analyze(root: Path, go: Path) -> dict[str, Any]:
    receipt = json.loads((root / "normal/binary-receipt.json").read_text())
    binary = root / "normal/binary/existing-go.exe"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if (
        not receipt["snapshot_accepted"]
        or digest != receipt["binary"]["source_sha256"]
        or digest != receipt["binary"]["retained_sha256"]
    ):
        raise ValueError("Exact executable snapshot is unverified")
    pairs, cases = case_pairs(root / "normal/observations")
    tail = tuple(p.lower() for p in PureWindowsPath(receipt["binary"]["source_path"]).parts[-2:])
    pe = pe_image(binary)
    trace = read_trace(root / "events.xml", pairs, tail)
    if not trace["loss"] or any(int(v) != 0 for row in trace["loss"] for v in row.values()):
        raise ValueError("Loss counters unavailable or nonzero")
    addresses = attach_frames(trace, pe)
    server = attach_server(trace, root / "events.xml", cases)
    resolved = symbolize(go, binary, addresses)
    return dict(
        binary_sha256=digest,
        pe=pe,
        cases=cases,
        events=trace["events"],
        reported_loss=trace["loss"],
        server=server,
        **resolved,
        limit="Only captured normalized Go frames are resolved; no absent higher-level caller is inferred.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--go", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.input.resolve(), args.go.resolve())
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(
        "Matched client close events:",
        len(result["events"]),
        "resolved Go PCs:",
        len(result["symbols"]),
    )
