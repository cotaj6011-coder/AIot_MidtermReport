import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from tools.capture_taichung import ROOT, capture_source, validate_payload


class TaichungCaptureTests(unittest.TestCase):
    def test_roadside_contract_and_unique_key(self):
        payload = [
            {"Section_ID": "A", "PS_ID": "1", "status": 0},
            {"Section_ID": "A", "PS_ID": "2", "status": 1},
        ]
        quality = validate_payload("roadside_space", payload)
        self.assertTrue(quality["valid"])
        self.assertEqual(quality["key_fields"], ["Section_ID", "PS_ID"])
        self.assertEqual(quality["duplicate_keys"], 0)

    def test_same_payload_is_stored_once_but_event_is_logged(self):
        raw = json.dumps([{"Section_ID": "A", "PS_ID": "1", "status": 0}]).encode()
        spec = {"url": "https://example.invalid", "kind": "roadside_space"}
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            with patch("tools.capture_taichung.fetch_bytes", return_value=(raw, 200, {})):
                first = capture_source("roadside", spec, output, max_retries=0)
                second = capture_source("roadside", spec, output, max_retries=0)
            self.assertFalse(first["duplicate_payload"])
            self.assertTrue(second["duplicate_payload"])
            self.assertEqual(len(list((output / "raw").rglob("*.json"))), 1)
            self.assertEqual(len((output / "logs/capture.jsonl").read_text(encoding="utf-8").splitlines()), 2)
            con = sqlite3.connect(output / "capture.sqlite3")
            try:
                observations = con.execute("SELECT observed_at,sha256,duplicate_payload FROM observations ORDER BY id").fetchall()
            finally:
                con.close()
            self.assertEqual(2, len(observations))
            self.assertNotEqual(observations[0][0], observations[1][0])
            self.assertEqual(observations[0][1], observations[1][1])
            self.assertEqual(1, observations[1][2])

    def test_failure_creates_alert_record(self):
        spec = {"url": "https://example.invalid", "kind": "roadside_space"}
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            with patch("tools.capture_taichung.fetch_bytes", side_effect=URLError("offline")):
                result = capture_source("roadside", spec, output, max_retries=0)
            self.assertFalse(result["success"])
            self.assertTrue((output / "alerts/alerts.jsonl").exists())

    def test_transient_failure_retries_with_backoff(self):
        raw = json.dumps([{"Section_ID": "A", "PS_ID": "1", "status": 0}]).encode()
        spec = {"url": "https://example.invalid", "kind": "roadside_space"}
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            with patch("tools.capture_taichung.fetch_bytes",
                       side_effect=[URLError("temporary"), (raw, 200, {})]), \
                 patch("tools.capture_taichung.time.sleep") as sleep:
                result = capture_source("roadside", spec, output, max_retries=1)
            self.assertTrue(result["success"])
            sleep.assert_called_once_with(1)


if __name__ == "__main__":
    unittest.main()
