"""Bind draft wording to evidence IDs; never confer human verification."""

import argparse
import csv
import hashlib
import json
import re
from collections.abc import Mapping, Sequence, Set
from pathlib import Path
from typing import Any

CLAIM = re.compile(r"\[claim:(C[0-9]{3,8})\]")
EVIDENCE = re.compile(r"\[evidence:((?:E[0-9]{3,8})(?:\s*,\s*E[0-9]{3,8})*)\]")
CITATION = re.compile(r"\[@E[0-9]{3,8}\]")
FIELDS = (
    "claim_id",
    "section",
    "claim_kind",
    "claim_text_sha256",
    "evidence_ids",
    "verification_status",
    "uncertainty",
    "analysis_intent",
)


def normalized_claim(text: str) -> str:
    """Match the scientific-writing skill's marker removal and whitespace rule."""
    return " ".join(CITATION.sub("", EVIDENCE.sub("", CLAIM.sub("", text))).split())


def bind_text(text: str, start: int = 1) -> tuple[str, list[dict[str, str]]]:
    existing = CLAIM.findall(text)
    if len(existing) != len(set(existing)):
        raise ValueError("duplicate claim ID")
    next_id = max([start - 1, *(int(value[1:]) for value in existing)]) + 1
    section = "Draft"
    rows, lines = [], []
    for line in text.splitlines():
        if line.startswith("#"):
            section = line.lstrip("# ")
        evidence = EVIDENCE.findall(line)
        if "[evidence:" in line and len(evidence) != 1:
            raise ValueError("malformed or repeated evidence marker")
        if evidence:
            claims = CLAIM.findall(line)
            if len(claims) > 1:
                raise ValueError("multiple claim IDs on one physical line")
            if not claims:
                claim_id = f"C{next_id:03d}"
                next_id += 1
                # Callback completes within this iteration before captured variables change.
                line = EVIDENCE.sub(lambda match: f"[claim:{claim_id}] " + match.group(), line)  # noqa: B023
            else:
                claim_id = claims[0]
            ids = [value.strip() for value in evidence[0].split(",")]
            kind = "declaration" if "declaration" in section.lower() else "factual"
            rows.append(
                dict(
                    claim_id=claim_id,
                    section=section,
                    claim_kind=kind,
                    claim_text_sha256=hashlib.sha256(
                        normalized_claim(line).encode("utf8")
                    ).hexdigest(),
                    evidence_ids=";".join(ids),
                    verification_status="unverified",
                    uncertainty="not_estimated",
                    analysis_intent="exploratory" if "E005" in ids else "descriptive",
                )
            )
        lines.append(line)
    return "\n".join(lines) + "\n", rows


def check_records(text: str, rows: Sequence[Mapping[Any, Any]], source_ids: Set[str]) -> None:
    """Check exact bindings only: matching hashes do not prove scientific truth."""
    actual = {}
    for line in text.splitlines():
        evidence, claims = EVIDENCE.findall(line), CLAIM.findall(line)
        if evidence and len(claims) != 1:
            raise ValueError("unbound evidence line")
        if claims:
            if len(claims) != 1 or len(evidence) != 1 or claims[0] in actual:
                raise ValueError("duplicate or malformed claim")
            actual[claims[0]] = (line, evidence[0])
    if len(rows) != len(actual) or len({r["claim_id"] for r in rows}) != len(rows):
        raise ValueError("claim registry population mismatch")
    for row in rows:
        if row["claim_id"] not in actual:
            raise ValueError("claim ID missing from draft")
        line, marker = actual[row["claim_id"]]
        digest = hashlib.sha256(normalized_claim(line).encode("utf8")).hexdigest()
        if digest != row["claim_text_sha256"]:
            raise ValueError("claim text hash mismatch")
        ids = {value.strip() for value in row["evidence_ids"].split(";")}
        if ids != {value.strip() for value in marker.split(",")} or not ids <= source_ids:
            raise ValueError("claim evidence binding mismatch")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("registry", type=Path)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument(
        "--bind", action="store_true", help="assign IDs and create an unverified registry"
    )
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    text = args.document.read_text(encoding="utf8")
    ids = {
        row["evidence_id"] for row in json.loads(args.sources.read_text(encoding="utf8"))["sources"]
    }
    rows: Sequence[Mapping[Any, Any]]
    if args.bind:
        if args.registry.exists():
            raise ValueError("registry exists; refusing to overwrite verification history")
        text, rows = bind_text(text, args.start)
        check_records(text, rows, ids)
        args.document.write_bytes(text.encode("utf8"))
        with args.registry.open("x", newline="", encoding="utf8") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    else:
        with args.registry.open(newline="", encoding="utf8") as stream:
            rows = list(csv.DictReader(stream))
        check_records(text, rows, ids)
    print(
        json.dumps(
            dict(
                claims=len(rows),
                bindings_valid=True,
                human_verification="not established by this check",
            )
        )
    )


if __name__ == "__main__":
    main()
