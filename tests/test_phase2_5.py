import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PHASE2 = ROOT / "data/historical/new_taipei_roadside/processed/phase2"


class Phase25AcceptanceTests(unittest.TestCase):
    def test_horizon_and_sample_key_invariants(self):
        audit = json.loads((PHASE2 / "phase2_5_audit.json").read_text(encoding="utf-8"))
        self.assertEqual(audit["invariants"]["non_future_targets"], 0)
        self.assertEqual(audit["invariants"]["wrong_horizon_rows"], 0)
        self.assertEqual(audit["invariants"]["duplicate_sample_keys"], 0)

    def test_aggregate_mae_does_not_hide_change_subsets(self):
        audit = json.loads((PHASE2 / "phase2_5_audit.json").read_text(encoding="utf-8"))
        for horizon in ("30", "60"):
            result = audit["horizons"][horizon]
            self.assertGreater(result["zero_change_ratio"], 0.8)
            changed = result["by_absolute_change"]["5+"]
            self.assertLess(changed["random_forest"]["mae"], changed["persistence"]["mae"])

    def test_taichung_capture_is_pilot_only(self):
        status = json.loads((ROOT / "data/taichung_capture/quality_status.json").read_text(encoding="utf-8"))
        self.assertEqual(status["capture_pipeline_readiness"], "READY_FOR_SCHEDULED_PILOT")
        self.assertEqual(status["training_data_readiness"], "NOT_READY")
        self.assertTrue(all(source["cadence_status"] == "UNVERIFIED"
                            for source in status["sources"].values()))


if __name__ == "__main__":
    unittest.main()
