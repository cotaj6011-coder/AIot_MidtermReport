from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.connectors.taichung_snapshot import TaichungSnapshotConnector
from src.services.taichung_refresh import RefreshPolicy, TaichungRefreshCoordinator
from tools.capture_taichung import ROOT, capture_source


class Phase45RefreshTests(unittest.TestCase):
    raw = json.dumps([{"Section_ID": "A", "PS_ID": "1", "status": 0,
                       "Lat": "24.16", "Lng": "120.64"}]).encode()
    spec = {"url": "https://example.invalid", "kind": "roadside_space"}

    def make_capture(self, output: Path) -> None:
        with patch("tools.capture_taichung.fetch_bytes", return_value=(self.raw, 200, {})):
            capture_source("roadside", self.spec, output, max_retries=0)

    @staticmethod
    def make_stale(database: Path) -> None:
        old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        con = sqlite3.connect(database)
        con.execute("UPDATE observations SET observed_at=?", (old,))
        con.execute("UPDATE capture_events SET observed_at=?", (old,))
        con.commit(); con.close()

    def coordinator(self, output: Path, capture=None, **policy) -> TaichungRefreshCoordinator:
        values = {"freshness_minutes": 30, "status_cache_ttl_seconds": 10,
                  "minimum_refresh_interval_seconds": 0,
                  "maximum_requests_per_source_per_hour": 12,
                  "request_timeout_seconds": 1, "maximum_retries": 0,
                  "single_flight_wait_seconds": 2,
                  "circuit_breaker_failure_threshold": 3,
                  "circuit_breaker_cooldown_seconds": 300}
        values.update(policy)
        return TaichungRefreshCoordinator(ROOT, output / "capture.sqlite3", output,
                                           RefreshPolicy(**values), capture=capture or capture_source)

    def test_duplicate_content_creates_new_observation_and_connector_uses_it(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            self.make_capture(output)
            first = TaichungSnapshotConnector(ROOT, output / "capture.sqlite3").fetch("roadside")
            time.sleep(0.002)
            self.make_capture(output)
            second = TaichungSnapshotConnector(ROOT, output / "capture.sqlite3").fetch("roadside")
            self.assertEqual(first.sha256, second.sha256)
            self.assertGreater(second.observed_at, first.observed_at)
            con = sqlite3.connect(output / "capture.sqlite3")
            try: self.assertEqual(2, con.execute("SELECT count(*) FROM observations").fetchone()[0])
            finally: con.close()

    def test_stale_snapshot_refreshes_only_after_valid_capture(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); self.make_capture(output); self.make_stale(output / "capture.sqlite3")
            def capture(*args, **kwargs):
                with patch("tools.capture_taichung.fetch_bytes", return_value=(self.raw, 200, {})):
                    return capture_source(*args, **kwargs)
            result = self.coordinator(output, capture).ensure_fresh(["roadside"])["sources"]["roadside"]
            self.assertEqual("refreshed", result["action"])
            self.assertTrue(result["fresh"])
            self.assertFalse(result["content_changed"])
            self.assertEqual("UNVERIFIED", result["source_freshness"])

    def test_fresh_snapshot_uses_ttl_cache_without_network(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); self.make_capture(output)
            calls = 0
            def capture(*args, **kwargs):
                nonlocal calls
                calls += 1
                return {"success": False, "error": "must not run"}
            coordinator = self.coordinator(output, capture)
            first = coordinator.ensure_fresh(["roadside"])["sources"]["roadside"]
            second = coordinator.ensure_fresh(["roadside"])["sources"]["roadside"]
            self.assertEqual("use_valid_snapshot", first["action"])
            self.assertEqual("TTL_HIT", second["cache"])
            self.assertEqual(0, calls)

    def test_concurrent_refresh_is_single_flight(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); self.make_capture(output); self.make_stale(output / "capture.sqlite3")
            calls = 0
            def capture(*args, **kwargs):
                nonlocal calls
                calls += 1; time.sleep(0.1)
                with patch("tools.capture_taichung.fetch_bytes", return_value=(self.raw, 200, {})):
                    return capture_source(*args, **kwargs)
            coordinator = self.coordinator(output, capture)
            results = []
            threads = [threading.Thread(target=lambda: results.append(coordinator.ensure_fresh(["roadside"]))) for _ in range(2)]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            self.assertEqual(1, calls)
            flights = {item["sources"]["roadside"]["single_flight"] for item in results}
            self.assertEqual({"OWNER", "JOINED"}, flights)

    def test_rate_limit_and_circuit_breaker_suppress_requests(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); self.make_capture(output)
            con = sqlite3.connect(output / "capture.sqlite3")
            con.execute("UPDATE observations SET observed_at=?", ((datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),))
            con.commit(); con.close()
            limited = self.coordinator(output, minimum_refresh_interval_seconds=3600)
            self.assertEqual("minimum_refresh_interval", limited.ensure_fresh(["roadside"])["sources"]["roadside"]["reason"])
            hourly = self.coordinator(output, maximum_requests_per_source_per_hour=1)
            self.assertEqual("hourly_rate_limit", hourly.ensure_fresh(["roadside"])["sources"]["roadside"]["reason"])
            calls = 0
            def failing(*args, **kwargs):
                nonlocal calls
                calls += 1
                return {"success": False, "error": "offline"}
            circuit = self.coordinator(output, failing, maximum_requests_per_source_per_hour=100)
            for _ in range(3): circuit.ensure_fresh(["roadside"])
            fourth = circuit.ensure_fresh(["roadside"])["sources"]["roadside"]
            self.assertEqual(3, calls)
            self.assertEqual("circuit_breaker_open", fourth["reason"])


if __name__ == "__main__":
    unittest.main()
