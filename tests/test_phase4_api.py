from __future__ import annotations

import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from web.backend.app import app


class Phase4ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def query(self, **overrides):
        payload = {
            "destination": {"label": "臺中市政府", "lat": 24.1618, "lng": 120.6466},
            "radius_km": 1.5,
            "max_walk_km": 1.5,
            "parking_type": "any",
            "top_k": 5,
            "replay_at_snapshot": True,
            "refresh_if_stale": False,
        }
        payload.update(overrides)
        return self.client.post("/api/agent/query", json=payload)

    def test_health_reports_loaded_model_status(self):
        response = self.client.get("/api/health")
        self.assertEqual(200, response.status_code)
        self.assertIn(response.json()["prediction"]["status"], {"DISABLED", "EXPERIMENTAL"})
        if response.json()["prediction"]["status"] == "EXPERIMENTAL":
            self.assertFalse(response.json()["prediction"]["production_go"])

    def test_quality_reports_capture_and_source_freshness_separately(self):
        response = self.client.get("/api/quality")
        self.assertEqual(200, response.status_code)
        for source in response.json()["sources"].values():
            self.assertIn(source["capture_freshness"], {"STALE", "CURRENT_CAPTURE"})
            self.assertEqual("UNVERIFIED", source["source_freshness"])

    def test_replay_returns_observed_candidates_with_disclaimer(self):
        payload = self.query().json()
        self.assertEqual("OFFLINE_SNAPSHOT_REPLAY", payload["mode"])
        self.assertTrue(payload["replay_disclaimer"])
        self.assertNotEqual("Predicted", payload["recommendations"][0]["availability_evidence_class"])
        self.assertEqual("DISABLED", payload["recommendations"][0]["future_availability"]["status"])

    def test_current_query_runs_safe_refresh_check(self):
        refresh = {"requested_at": "2026-11-11T00:00:00+00:00", "force_requested": False,
                   "sources": {"roadside": {"action": "use_valid_snapshot"},
                               "offstreet": {"action": "use_valid_snapshot"}}}
        with patch("web.backend.app.REFRESH_COORDINATOR.ensure_fresh", return_value=refresh) as ensure:
            payload = self.query(replay_at_snapshot=False, refresh_if_stale=True).json()
        ensure.assert_called_once_with(["roadside", "offstreet"])
        self.assertEqual("CURRENT_DATA_CHECK", payload["mode"])
        self.assertEqual(refresh, payload["refresh"])

    def test_unknown_fee_is_not_fabricated(self):
        payload = self.query(parking_type="offstreet", max_budget=40).json()
        self.assertIsNone(payload["recommendations"][0]["fee"]["value"])
        self.assertEqual("Unknown", payload["recommendations"][0]["fee"]["evidence_class"])
        roadside = self.query(parking_type="roadside", max_budget=40).json()
        self.assertEqual(20, roadside["recommendations"][0]["fee"]["value"])
        self.assertEqual("Estimated", roadside["recommendations"][0]["fee"]["evidence_class"])
        self.assertIn("08:00–20:00", roadside["recommendations"][0]["business_hours"]["value"])

    def test_no_candidate_and_invalid_input(self):
        self.assertEqual("no_candidates", self.query(radius_km=0.01, max_walk_km=0.01).json()["status"])
        self.assertEqual(422, self.query(radius_km=0).status_code)

    def test_geocode_proxy_normalizes_osm_response(self):
        request = httpx.Request("GET", "https://nominatim.openstreetmap.org/search")
        response = httpx.Response(200, request=request, json=[{"display_name": "臺中車站", "lat": "24.137", "lon": "120.686"}])
        with patch("web.backend.app.httpx.get", return_value=response):
            payload = self.client.get("/api/geocode", params={"q": "臺中車站"}).json()
        self.assertEqual("OpenStreetMap Nominatim", payload["provider"])
        self.assertEqual(24.137, payload["results"][0]["lat"])

    def test_geocode_api_failure_is_explicit(self):
        with patch("web.backend.app.httpx.get", side_effect=httpx.ConnectError("down")):
            response = self.client.get("/api/geocode", params={"q": "臺中車站"})
        self.assertEqual(502, response.status_code)

    def test_manual_refresh_endpoint_remains_rate_controlled_by_coordinator(self):
        refresh = {"requested_at": "2026-11-11T00:00:00+00:00", "force_requested": True,
                   "sources": {"roadside": {"action": "refresh_suppressed",
                                             "reason": "minimum_refresh_interval"}}}
        with patch("web.backend.app.REFRESH_COORDINATOR.ensure_fresh", return_value=refresh) as ensure:
            response = self.client.post("/api/data/refresh", json={"source": "roadside"})
        self.assertEqual(200, response.status_code)
        self.assertEqual("refresh_suppressed", response.json()["sources"]["roadside"]["action"])
        ensure.assert_called_once_with(["roadside"], force=True)


if __name__ == "__main__":
    unittest.main()
