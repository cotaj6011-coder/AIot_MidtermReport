from __future__ import annotations

import unittest
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.agent.taichung_mvp import TaichungInformationAgent, ToolSpec
from tests.test_taichung_agent_mvp import NOW, query, snapshot
from web.backend.app import app


class AgentV2UpgradeTests(unittest.TestCase):
    def test_require_available_now_skips_zero_space_roadside_but_keeps_offstreet(self):
        roadside_records = (
            {"Section_ID": "FULL_NEAR", "PS_ID": "1", "Lat": "24.1400", "Lng": "120.6700", "status": "1"},
            {"Section_ID": "OPEN_FAR", "PS_ID": "1", "Lat": "24.1425", "Lng": "120.6725", "status": "0"},
        )
        offstreet_records = (
            {"ID": "OFF_1", "Position": "近處停車場", "Lat": "24.1405", "Lng": "120.6705", "TotalCar": "20", "AvailableCarRGB": "B"},
        )
        agent = TaichungInformationAgent(
            {
                "road": ToolSpec("road", "roadside", "road", lambda: snapshot("roadside", records=roadside_records)),
                "off": ToolSpec("off", "offstreet", "off", lambda: snapshot("offstreet", records=offstreet_records)),
            }
        )
        result = agent.run(query("any", require_available_now=True), NOW)
        self.assertEqual("ok", result.status)
        keys = [item["entity_key"] for item in result.recommendations]
        self.assertNotIn("roadside:FULL_NEAR", keys)
        self.assertIn("roadside:OPEN_FAR", keys)
        self.assertIn("offstreet:OFF_1", keys)

    def test_stateful_replan_excludes_reported_full_and_preserves_constraints(self):
        roadside_records = (
            {"Section_ID": "S1", "PS_ID": "1", "Lat": "24.1400", "Lng": "120.6700", "status": "0"},
            {"Section_ID": "S2", "PS_ID": "1", "Lat": "24.1415", "Lng": "120.6715", "status": "0"},
            {"Section_ID": "S3", "PS_ID": "1", "Lat": "24.1430", "Lng": "120.6730", "status": "0"},
        )
        agent = TaichungInformationAgent(
            {"road": ToolSpec("road", "roadside", "road", lambda: snapshot("roadside", records=roadside_records))}
        )
        first = agent.run(query("roadside", radius_km=1.2, max_walk_km=1.2, max_budget=40), NOW)
        self.assertEqual("roadside:S1", first.recommendations[0]["entity_key"])

        second = agent.run(
            query(
                "roadside",
                radius_km=1.2,
                max_walk_km=1.2,
                max_budget=40,
                excluded_entity_keys=["roadside:S1"],
            ),
            NOW,
        )
        self.assertEqual("ok", second.status)
        self.assertEqual("roadside:S2", second.recommendations[0]["entity_key"])
        self.assertEqual(1.2, second.intent["radius_km"])
        self.assertEqual(40.0, second.intent["max_budget"])
        self.assertTrue(any(step.get("action") == "exclude_reported_full" for step in second.trace))

        third = agent.run(
            query(
                "roadside",
                radius_km=1.2,
                max_walk_km=1.2,
                max_budget=40,
                excluded_entity_keys=["roadside:S1", "roadside:S2"],
            ),
            NOW,
        )
        self.assertEqual("roadside:S3", third.recommendations[0]["entity_key"])
        self.assertNotIn("roadside:S1", [r["entity_key"] for r in third.recommendations])
        self.assertNotIn("roadside:S2", [r["entity_key"] for r in third.recommendations])

    def test_no_candidates_suggests_single_step_offstreet_followup(self):
        roadside_far = ({"Section_ID": "FAR", "PS_ID": "1", "Lat": "24.2000", "Lng": "120.7200", "status": "0"},)
        offstreet_near = ({"ID": "HSR_LOT", "Position": "高鐵旁停車場", "Lat": "24.1402", "Lng": "120.6702", "TotalCar": "50", "AvailableCarRGB": "G"},)
        agent = TaichungInformationAgent(
            {
                "road": ToolSpec("road", "roadside", "road", lambda: snapshot("roadside", records=roadside_far)),
                "off": ToolSpec("off", "offstreet", "off", lambda: snapshot("offstreet", records=offstreet_near)),
            }
        )
        result = agent.run(query("roadside", radius_km=1.0, max_walk_km=1.0), NOW)
        self.assertEqual("no_candidates", result.status)
        self.assertIsNotNone(result.followup_question)
        self.assertEqual("no_candidates_recovery", result.followup_question["kind"])
        option_ids = [opt["id"] for opt in result.followup_question["options"]]
        self.assertIn("allow_offstreet", option_ids)

    def test_nl_query_requests_clarification_when_destination_missing(self):
        client = TestClient(app)
        response = client.post(
            "/api/agent/nl-query",
            json={
                "prompt": "幫我找停車位",
                "replay_at_snapshot": True,
                "refresh_if_stale": False,
                "require_explicit_destination": True,
            },
        )
        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("clarification_required", payload["status"])
        self.assertEqual([], payload["recommendations"])
        self.assertEqual("destination_clarification", payload["followup_question"]["kind"])
        self.assertGreaterEqual(len(payload["followup_question"]["options"]), 3)

    def test_preference_bias_respects_hard_walking_constraint(self):
        # NEAR_FEW: close (0.11 km), 1/10 spaces
        # MID_MANY: moderate (0.45 km), 10/10 spaces
        # OUT_OF_RANGE: 1.5 km (exceeds max_walk_km=0.8), 20/20 spaces -> must always be excluded
        roadside_records = (
            [{"Section_ID": "NEAR_FEW", "PS_ID": "1", "Lat": "24.1410", "Lng": "120.6700", "status": "0"}]
            + [{"Section_ID": "NEAR_FEW", "PS_ID": str(i), "Lat": "24.1410", "Lng": "120.6700", "status": "1"} for i in range(2, 11)]
            + [{"Section_ID": "MID_MANY", "PS_ID": str(i), "Lat": "24.1440", "Lng": "120.6700", "status": "0"} for i in range(1, 11)]
            + [{"Section_ID": "OUT_OF_RANGE", "PS_ID": str(i), "Lat": "24.1535", "Lng": "120.6700", "status": "0"} for i in range(1, 21)]
        )
        agent = TaichungInformationAgent(
            {"road": ToolSpec("road", "roadside", "road", lambda: snapshot("roadside", records=roadside_records))}
        )
        closer_res = agent.run(
            query("roadside", radius_km=0.8, max_walk_km=0.8, preference_bias="closer"),
            NOW,
        )
        more_res = agent.run(
            query("roadside", radius_km=0.8, max_walk_km=0.8, preference_bias="more_spaces"),
            NOW,
        )
        self.assertEqual("roadside:NEAR_FEW", closer_res.recommendations[0]["entity_key"])
        self.assertEqual("roadside:MID_MANY", more_res.recommendations[0]["entity_key"])
        self.assertNotIn("roadside:OUT_OF_RANGE", [item["entity_key"] for item in more_res.recommendations])


if __name__ == "__main__":
    unittest.main()
