from __future__ import annotations

import unittest
from fastapi.testclient import TestClient

from src.agent.nl_parser import parse_nl_query
from web.backend.app import app


class NLGenerativeUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_parse_nl_query_extracts_landmark_arrival_budget_and_walk(self):
        parsed = parse_nl_query("30分鐘後騎機車去逢甲夜市，預算20元內、步行500公尺內實際步行")
        q = parsed["query"]
        self.assertEqual("逢甲夜市", q["destination"]["label"])
        self.assertEqual(30, q["arrival_minutes"])
        self.assertEqual("motorcycle", q["vehicle_type"])
        self.assertEqual(20.0, q["max_budget"])
        self.assertTrue(q["require_known_fee"])
        self.assertEqual(0.5, q["max_walk_km"])
        self.assertEqual(1.0, q["radius_km"])
        self.assertEqual("pedestrian_route", q["walking_mode"])
        self.assertTrue(parsed["landmark_matched"])

    def test_parse_nl_query_uses_fallback_destination_and_special_space(self):
        fallback = {"label": "自訂座標", "lat": 24.15, "lng": 120.66}
        parsed = parse_nl_query("1小時後開車找電動車充電位", fallback_destination=fallback)
        q = parsed["query"]
        self.assertEqual(fallback, q["destination"])
        self.assertFalse(parsed["landmark_matched"])
        self.assertEqual(60, q["arrival_minutes"])
        self.assertEqual("car", q["vehicle_type"])
        self.assertEqual("electric", q["space_type"])
        self.assertIsNone(q["max_budget"])

    def test_nl_query_endpoint_returns_parsed_query_trace_and_ui_blocks(self):
        response = self.client.post(
            "/api/agent/nl-query",
            json={
                "prompt": "30 分鐘後到台中市政府，找路邊停車位",
                "replay_at_snapshot": True,
                "refresh_if_stale": False,
            },
        )
        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("OFFLINE_SNAPSHOT_REPLAY", payload["mode"])
        self.assertEqual("nl_intent_parse", payload["trace"][0]["stage"])
        self.assertEqual("臺中市政府", payload["parsed_query"]["destination"]["label"])
        self.assertEqual("roadside", payload["parsed_query"]["parking_type"])
        block_types = [block["type"] for block in payload["ui_blocks"]]
        self.assertIn("executive_summary", block_types)
        self.assertIn("execution_timeline", block_types)
        self.assertTrue(
            "risk_comparison_chart" in block_types or "hitl_recovery" in block_types
        )

    def test_nl_query_no_candidates_returns_hitl_recovery_block(self):
        response = self.client.post(
            "/api/agent/nl-query",
            json={
                "prompt": "到台中市政府，100公尺內，預算5元",
                "replay_at_snapshot": True,
                "refresh_if_stale": False,
            },
        )
        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("no_candidates", payload["status"])
        block_types = [block["type"] for block in payload["ui_blocks"]]
        self.assertIn("hitl_recovery", block_types)

    def test_nl_query_roadside_with_budget_40_uses_roadside_baseline_and_hours(self):
        response = self.client.post(
            "/api/agent/nl-query",
            json={
                "prompt": "30 分鐘後到台中市政府找路邊車位，預算 40 元內",
                "replay_at_snapshot": True,
                "refresh_if_stale": False,
            },
        )
        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("ok", payload["status"])
        self.assertGreater(len(payload["recommendations"]), 0)
        top = payload["recommendations"][0]
        self.assertEqual("roadside", top["source_type"])
        self.assertEqual(20, top["fee"]["value"])
        self.assertEqual("Estimated", top["fee"]["evidence_class"])
        self.assertIn("08:00–20:00", top["business_hours"]["value"])


if __name__ == "__main__":
    unittest.main()
