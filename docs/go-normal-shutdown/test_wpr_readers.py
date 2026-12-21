"""Synthetic XML contracts; no TLS requests or model execution."""

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import extract_process_wpr
import extract_wpr


class ProviderMetadataTests(unittest.TestCase):
    def test_classic_extended_event_guid_is_retained(self) -> None:
        event = ET.fromstring(  # noqa: S314 -- fixed synthetic literal
            '<Event><System><Provider Guid="system-trace-guid"/></System>'
            "<RenderingInfo><EventName>Process</EventName></RenderingInfo>"
            "<ExtendedTracingInfo><EventGuid>process-class-guid</EventGuid>"
            "</ExtendedTracingInfo></Event>"
        )
        header, _ = extract_wpr.metadata(event)
        self.assertEqual(header["EventGuid"], "process-class-guid")
        self.assertEqual(header["EventName"], "Process")

    def test_rendering_provider_does_not_erase_system_guid(self) -> None:
        event = ET.fromstring(  # noqa: S314 -- fixed synthetic literal, no external XML
            '<Event><System><Provider Guid="known-guid"/></System>'
            "<RenderingInfo><Provider>display name</Provider></RenderingInfo></Event>"
        )
        header, _ = extract_wpr.metadata(event)
        self.assertEqual(header["Provider"], {"Guid": "known-guid"})

    def test_classic_process_guid_and_pid_survive_rendering_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paired = root / "paired.json"
            paired.write_text(
                json.dumps(
                    {
                        "cases": {
                            "request-01": {
                                "tcp_events": [{"side": "client", "data": {"ProcessId": "123"}}]
                            }
                        }
                    }
                )
            )
            trace = root / "events.xml"
            trace.write_text(
                '<Events><Event><System><Provider Guid="'
                + extract_process_wpr.PROCESS_GUID
                + '"/></System><EventData><Data Name="ProcessId">123</Data>'
                '<Data Name="CommandLine">not retained</Data></EventData>'
                "<RenderingInfo><Provider>Process</Provider></RenderingInfo></Event></Events>"
            )
            result = extract_process_wpr.extract(trace, paired)
            self.assertEqual(len(result["process_events"]), 1)
            self.assertEqual(result["process_events"][0]["case"], "request-01")
            self.assertNotIn("CommandLine", result["process_events"][0]["data"])


if __name__ == "__main__":
    unittest.main()
