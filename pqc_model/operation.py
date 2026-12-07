"""Create a request whose identity can be checked at both ends of the connection."""

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class Operation:
    operation_id: str
    payload: bytes

    @classmethod
    def create(cls) -> Self:
        operation_id = uuid.uuid4().hex
        # Only synthetic data belongs in this lab. Include the ID inside the body
        # so a matching URL alone cannot be mistaken for matching request content.
        payload = json.dumps(
            {"operation_id": operation_id, "message": "Harmless Milestone 1 test payload"},
            sort_keys=True,
        ).encode("utf-8")
        return cls(operation_id, payload)

    @property
    def payload_sha256(self) -> str:
        return hashlib.sha256(self.payload).hexdigest()

    @property
    def acknowledgement(self) -> dict[str, str]:
        return {"operation_id": self.operation_id, "payload_sha256": self.payload_sha256}
