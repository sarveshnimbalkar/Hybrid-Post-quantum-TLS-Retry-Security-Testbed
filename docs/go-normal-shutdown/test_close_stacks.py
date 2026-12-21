"""Offline attribution controls; no TLS traffic or injected process failures."""

import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import analyze_close_stacks as reader
from check_wpr import timestamp_ns


def image_action(opcode: str, fraction: int) -> dict[str, Any]:
    return dict(
        header={
            "Opcode": opcode,
            "TimeCreated": {"SystemTime": f"2026-12-21T00:00:00.{fraction:09}+00:00"},
        },
        data={"FileName": "example.dll", "ImageBase": "0x800", "ImageSize": "0x20"},
    )


class CloseStackTests(unittest.TestCase):
    def test_changed_unload_extent_cannot_expand_attribution(self) -> None:
        unload = image_action("UnLoad", 100)
        unload["data"]["ImageSize"] = "0x30"
        windows = reader.module_windows([image_action("Load", 0), unload])
        begin = timestamp_ns("2026-12-21T00:00:00.000000000+00:00")
        frames = reader.modules_for_stack({"pcs": ["0x810", "0x825"]}, begin + 50, windows)
        self.assertEqual(frames[0]["module"], "example.dll")
        self.assertIsNone(frames[1]["module"])

    def test_reloaded_module_has_separate_lifetimes(self) -> None:
        windows = reader.module_windows(
            [
                image_action("Load", 0),
                image_action("UnLoad", 100),
                image_action("Load", 200),
                image_action("UnLoad", 300),
            ]
        )
        self.assertEqual(len(windows), 2)

    def test_system_stack_and_context_identity(self) -> None:
        event = ET.fromstring(  # noqa: S314 -- fixed synthetic literal
            "<Event><System><Stack><MatchId>0x4</MatchId><Address>0x810</Address>"
            "</Stack></System></Event>"
        )
        stack = reader.stack_info(event)
        self.assertEqual(stack, {"match_id": "0x4", "pcs": ["0x810"]})
        key = reader.stack_key({"Execution": {"ProcessID": "10", "ThreadID": "2"}}, stack)
        wrong = reader.stack_key({"Execution": {"ProcessID": "20", "ThreadID": "2"}}, stack)
        self.assertNotEqual(key, wrong)
        self.assertIsNone(reader.stack_key({}, {"match_id": "0x0", "pcs": []}))

    def test_pc_normalization_requires_actual_image_range(self) -> None:
        image = {"preferred_base": 0x140000000, "size": 0x20}
        self.assertEqual(reader.normalize_pc(0x810, 0x800, image), 0x140000010)
        self.assertIsNone(reader.normalize_pc(0x7FF, 0x800, image))
        self.assertIsNone(reader.normalize_pc(0x820, 0x800, image))

    def test_endpoint_owner_does_not_override_execution_process(self) -> None:
        header = {
            "Execution": {"ProcessID": "20", "ThreadID": "2"},
            "TimeCreated": {"SystemTime": "2026-12-21T00:00:00.000000000+00:00"},
        }
        event = {
            "header": header,
            "data": {"ProcessId": "10"},
            "stack": {"match_id": "0x1", "pcs": ["0x810"]},
        }
        trace: dict[str, Any] = {"events": [event], "images": [], "users": {}}
        self.assertEqual(
            reader.attach_frames(trace, {"preferred_base": 0x140000000, "size": 0x20}), []
        )
        self.assertIsNone(event["image_window"])
        self.assertEqual(event["normalized_go_pcs"], [])

    def test_expired_and_overlapping_modules_cannot_be_guessed(self) -> None:
        windows = reader.module_windows([image_action("Load", 0), image_action("UnLoad", 100)])
        stack = {"pcs": ["0x810"]}
        begin = timestamp_ns("2026-12-21T00:00:00.000000000+00:00")
        self.assertEqual(
            reader.modules_for_stack(stack, begin + 50, windows)[0]["module"], "example.dll"
        )
        self.assertIsNone(reader.modules_for_stack(stack, begin + 101, windows)[0]["module"])
        with self.assertRaisesRegex(ValueError, "Ambiguous overlapping"):
            reader.modules_for_stack(stack, begin + 50, windows + windows)

    def test_pe_preferred_base_is_read_without_execution(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.exe"
            binary = bytearray(512)
            binary[:2] = b"MZ"
            struct.pack_into("<I", binary, 60, 128)
            binary[128:132] = b"PE\0\0"
            struct.pack_into("<H", binary, 152, 0x20B)
            struct.pack_into("<Q", binary, 176, 0x140000000)
            struct.pack_into("<I", binary, 208, 0x1000)
            path.write_bytes(binary)
            self.assertEqual(reader.pe_image(path), {"preferred_base": 0x140000000, "size": 0x1000})
            path.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "Expected retained PE"):
                reader.pe_image(path)


if __name__ == "__main__":
    unittest.main()
