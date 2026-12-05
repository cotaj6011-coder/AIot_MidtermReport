import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.agent import TaichungInformationAgent, ToolSpec, parse_intent
from src.connectors.taichung_snapshot import Snapshot

NOW = datetime(2026, 11, 10, 1, 0, tzinfo=timezone.utc)


def snapshot(source="roadside", age=1, records=None):
    if records is None:
        records = ({"Section_ID": "S1", "PS_ID": "1", "Lat": "24.14", "Lng": "120.67", "status": "0"},)
    flags = ["source_timestamp_unavailable"]
    if source == "offstreet": flags.append("numeric_availability_unverified")
    return Snapshot(source, NOW - timedelta(minutes=age), None, f"raw/{source}.json", f"hash-{source}",
                    {"valid": True, "flags": flags}, tuple(records))


def query(kind="any", **extra):
    return {"destination": {"label": "test", "lat": 24.14, "lng": 120.67},
            "radius_km": 1.0, "parking_type": kind, **extra}


class TaichungAgentMvpTests(unittest.TestCase):
    def test_intent_parser_requires_coordinates(self):
        with self.assertRaises(ValueError): parse_intent({"destination": "臺中車站"})

    def test_tool_selection_respects_parking_type(self):
        calls = {"road": 0, "off": 0}
        def road(): calls["road"] += 1; return snapshot()
        def off(): calls["off"] += 1; return snapshot("offstreet", records=({"ID":"P1","Lat":"24.14","Lng":"120.67","TotalCar":"10","AvailableCarRGB":"G"},))
        agent = TaichungInformationAgent({"road": ToolSpec("road", "roadside", "road", road), "off": ToolSpec("off", "offstreet", "off", off)})
        result = agent.run(query("roadside"), NOW)
        self.assertEqual(result.status, "ok"); self.assertEqual(calls, {"road": 1, "off": 0})

    def test_multiple_sources_are_combined(self):
        off = snapshot("offstreet", records=({"ID":"P1","Lat":"24.14","Lng":"120.67","TotalCar":"10","AvailableCarRGB":"G"},))
        agent = TaichungInformationAgent({"road": ToolSpec("road", "roadside", "road", lambda:snapshot()),
                                          "off": ToolSpec("off", "offstreet", "off", lambda:off)})
        result = agent.run(query("any"), NOW)
        self.assertEqual({item["source_type"] for item in result.recommendations}, {"roadside", "offstreet"})
        self.assertTrue(all(item["future_availability"]["status"] == "DISABLED" for item in result.recommendations))

    def test_stale_snapshot_is_rejected(self):
        agent = TaichungInformationAgent({"road": ToolSpec("road", "roadside", "road", lambda:snapshot(age=60))})
        result = agent.run(query("roadside"), NOW)
        self.assertEqual(result.status, "no_candidates")
        self.assertTrue(any(item.get("reason") == "capture_stale" for item in result.trace))

    def test_failure_retries_and_replans(self):
        calls = {"broken": 0}
        def broken(): calls["broken"] += 1; raise TimeoutError
        off = snapshot("offstreet", records=({"ID":"P1","Lat":"24.14","Lng":"120.67","TotalCar":"10","AvailableCarRGB":"R"},))
        agent = TaichungInformationAgent({"broken": ToolSpec("broken", "roadside", "road", broken),
                                          "off": ToolSpec("off", "offstreet", "off", lambda:off)}, max_retries=1)
        result = agent.run(query("any"), NOW)
        self.assertEqual(result.status, "ok"); self.assertEqual(calls["broken"], 2); self.assertEqual(result.replans, 1)

    def test_unknown_fee_is_not_fabricated(self):
        off = snapshot("offstreet", records=({"ID":"P1","Lat":"24.14","Lng":"120.67","TotalCar":"10","AvailableCarRGB":"G"},))
        agent = TaichungInformationAgent({"off": ToolSpec("off", "offstreet", "off", lambda:off)})
        result = agent.run(query("offstreet", max_budget=50), NOW)
        self.assertIsNone(result.recommendations[0]["fee"]["value"])
        self.assertEqual(result.recommendations[0]["budget_constraint"], "UNKNOWN_NOT_VERIFIED")
        self.assertIsNone(result.recommendations[0]["observed_available_spaces"])

    def test_strict_known_fee_and_no_spatial_candidate(self):
        off = snapshot("offstreet", records=({"ID":"P1","Lat":"25.0","Lng":"121.0","TotalCar":"10","AvailableCarRGB":"G"},))
        agent = TaichungInformationAgent({"off": ToolSpec("off", "offstreet", "off", lambda:off)})
        self.assertEqual(agent.run(query("offstreet", max_budget=50, require_known_fee=True), NOW).status, "no_candidates")

    def test_duplicate_query_uses_cache(self):
        calls = {"count": 0}
        def tool(): calls["count"] += 1; return snapshot()
        agent = TaichungInformationAgent({"road": ToolSpec("road", "roadside", "road", tool)})
        agent.run(query("roadside"), NOW); second = agent.run(query("roadside"), NOW)
        self.assertEqual(calls["count"], 1)
        self.assertEqual(second.trace[-1]["stage"], "cache")

    def test_decision_trace_is_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.jsonl"
            agent = TaichungInformationAgent({"road": ToolSpec("road", "roadside", "road", lambda:snapshot())}, path)
            agent.run(query("roadside"), NOW)
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__": unittest.main()
