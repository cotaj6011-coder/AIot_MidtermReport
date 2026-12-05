import json
import unittest
import zipfile
from pathlib import Path

from tools.integrate_new_taipei import (
    EXTRACTED,
    MANIFEST,
    MODEL_REPORT,
    RAW,
    EXPECTED_MONTHS,
    safe_member_name,
    source_inventory,
)


class NewTaipeiIntegrationTests(unittest.TestCase):
    def test_expected_month_range_and_known_gap(self):
        inventory = source_inventory()
        self.assertEqual(EXPECTED_MONTHS[0], "202505")
        self.assertEqual(EXPECTED_MONTHS[-1], "202611")
        self.assertIn("202608", inventory["missing_months"])
        self.assertFalse(inventory["archives"]["202512"]["valid_zip"])
        self.assertEqual(inventory["archives"]["202511"]["files"], 0)

    def test_zip_slip_is_rejected(self):
        malicious = zipfile.ZipInfo("../../escape.jsonl")
        with self.assertRaises(ValueError):
            safe_member_name(malicious, "202505", set())

    def test_completed_archives_match_extracted_file_counts(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for month, record in manifest["archives"].items():
            if record.get("status") == "complete":
                actual = len(list((EXTRACTED / month).glob("*.jsonl")))
                self.assertEqual(actual, record["files"], month)
                self.assertEqual(record.get("completed_files", 0), record["files"], month)

    def test_model_report_prohibits_deserialization(self):
        report = json.loads(MODEL_REPORT.read_text(encoding="utf-8"))
        self.assertFalse(report["model"]["trusted"])
        self.assertFalse(report["model"]["deserialized"])
        self.assertFalse(report["compatibility"]["safe_inference_run"])


if __name__ == "__main__":
    unittest.main()
