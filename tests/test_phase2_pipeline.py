import hashlib
import json
import unittest
from pathlib import Path

import duckdb

from tools.phase2_pipeline import normalized_identity

ROOT = Path(__file__).resolve().parents[1]
PHASE2 = ROOT / "data/historical/new_taipei_roadside/processed/phase2"


class Phase2PipelineTests(unittest.TestCase):
    def test_identity_is_conservative_composite(self):
        first = normalized_identity("101", {"Zh_tw": "新北市中和區甲路"})
        second = normalized_identity("101", {"Zh_tw": "新北市中和區乙路"})
        self.assertNotEqual(first[0], second[0])

    def test_blank_id_does_not_collapse_different_names(self):
        first = normalized_identity("   ", {"Zh_tw": "新北市中和區甲路"})
        second = normalized_identity("", {"Zh_tw": "新北市板橋區乙路"})
        self.assertNotEqual(first[0], second[0])
        self.assertEqual(first[2], "")

    def test_raw_identity_is_preserved(self):
        identity = normalized_identity(" 101 ", {"Zh_tw": " 新北市中和區甲路 "})
        self.assertEqual(identity[1], " 101 ")
        self.assertEqual(identity[3], " 新北市中和區甲路 ")
        self.assertEqual(identity[2], "101")

    def test_full_build_and_feature_counts_are_authoritative(self):
        build = json.loads((PHASE2 / "build_report.json").read_text(encoding="utf-8"))
        features = json.loads((PHASE2 / "feature_report.json").read_text(encoding="utf-8"))
        self.assertEqual(build["source_files"], 363)
        self.assertEqual(build["input_rows"], 61_550_068)
        self.assertEqual(features["valid_observation_rows"], build["observation_rows"])
        self.assertEqual(features["regularized_rows"],
                         features["valid_observation_rows"] + features["missing_observation_rows"])

    def test_supervised_targets_are_exact_horizons(self):
        pattern = str(PHASE2 / "features/supervised/*.parquet").replace("\\", "/")
        invalid = duckdb.connect().execute(f"""SELECT count(*) FROM read_parquet('{pattern}')
            WHERE target_time != bucket_time + horizon_minutes * INTERVAL 1 MINUTE""").fetchone()[0]
        self.assertEqual(invalid, 0)

    def test_trained_model_registry_hashes_match(self):
        model_dir = ROOT / "models/new_taipei/phase2"
        registry = json.loads((model_dir / "model_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(len(registry["trusted_local_artifacts"]), 4)
        for name, expected in registry["trusted_local_artifacts"].items():
            self.assertEqual(hashlib.sha256((model_dir / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()
