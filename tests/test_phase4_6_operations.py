from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from fastapi.testclient import TestClient

from src.storage.taichung_sqlite import connect_database
from tools.backup_taichung_sqlite import create_backup
from tools.capture_taichung import CaptureRunLock, ROOT, capture_source, init_database
from tools.monitor_taichung import build_status
from web.backend.app import app


class Phase46OperationsTests(unittest.TestCase):
    raw = json.dumps([{"Section_ID": "A", "PS_ID": "1", "status": 0,
                       "Lat": "24.16", "Lng": "120.64"}]).encode()
    spec = {"url": "https://example.invalid", "kind": "roadside_space"}

    def test_sqlite_wal_indexes_and_online_backup(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); database = output / "capture.sqlite3"
            con = init_database(database)
            self.assertEqual("wal", con.execute("PRAGMA journal_mode").fetchone()[0].lower())
            indexes = {row[1] for row in con.execute("PRAGMA index_list(observations)")}
            self.assertIn("idx_observations_source_time", indexes)
            con.close()
            with patch("tools.capture_taichung.fetch_bytes", return_value=(self.raw, 200, {})):
                capture_source("roadside", self.spec, output, max_retries=0)
            backup = create_backup(database, output / "backups", retain=2)
            restored = sqlite3.connect(backup)
            try:
                self.assertEqual("ok", restored.execute("PRAGMA integrity_check").fetchone()[0])
                self.assertEqual(1, restored.execute("SELECT count(*) FROM observations").fetchone()[0])
            finally: restored.close()

    def test_cross_process_lock_suppresses_duplicate_and_recovers_stale_lock(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            lock_path = Path(temporary) / ".capture.lock"
            with CaptureRunLock(lock_path):
                with self.assertRaisesRegex(RuntimeError, "capture_already_running"):
                    with CaptureRunLock(lock_path):
                        pass
            lock_path.write_text("stale", encoding="utf-8")
            old = datetime.now().timestamp() - 700
            import os
            os.utime(lock_path, (old, old))
            with CaptureRunLock(lock_path, stale_seconds=600):
                self.assertTrue(lock_path.exists())
            self.assertFalse(lock_path.exists())

    def test_monitor_reports_failures_gap_disk_and_integrity(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary); database = output / "capture.sqlite3"
            with patch("tools.capture_taichung.fetch_bytes", return_value=(self.raw, 200, {})):
                capture_source("roadside", self.spec, output, max_retries=0)
            with patch("tools.capture_taichung.fetch_bytes", side_effect=URLError("offline")):
                capture_source("roadside", self.spec, output, max_retries=0)
            old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            con = connect_database(database)
            con.execute("UPDATE observations SET observed_at=?", (old,)); con.commit(); con.close()
            status = build_status(database)
            source = status["sources"]["roadside"]
            self.assertEqual(1, source["consecutive_failures"])
            self.assertEqual("GAP_DETECTED", source["gap_status"])
            self.assertEqual("ok", status["operations"]["database_integrity"])
            self.assertGreater(status["operations"]["disk_free_bytes"], 0)

    def test_management_endpoint_is_loopback_only_and_optional_token_is_enforced(self):
        remote = TestClient(app, client=("192.0.2.10", 50000))
        self.assertEqual(403, remote.post("/api/data/refresh", json={"source": "roadside"}).status_code)
        local = TestClient(app)
        with patch.dict("os.environ", {"TAICHUNG_ADMIN_TOKEN": "secret"}):
            self.assertEqual(401, local.post("/api/data/refresh", json={"source": "roadside"}).status_code)
            with patch("web.backend.app.REFRESH_COORDINATOR.ensure_fresh", return_value={"sources": {}}):
                response = local.post("/api/data/refresh", json={"source": "roadside"},
                                      headers={"X-Admin-Token": "secret"})
            self.assertEqual(200, response.status_code)


if __name__ == "__main__":
    unittest.main()
