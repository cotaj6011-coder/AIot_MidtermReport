"""Summarize Taichung capture health without making network requests."""
from __future__ import annotations

import json
import sqlite3
import statistics
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.storage.taichung_sqlite import connect_database

CAPTURE = ROOT / "data/taichung_capture"


def build_status(database: Path = CAPTURE / "capture.sqlite3") -> dict:
    con = connect_database(database)
    now = datetime.now(timezone.utc)
    expected_minutes = {"roadside": 10, "offstreet": 1440}
    sources = [row[0] for row in con.execute("SELECT DISTINCT source FROM capture_events ORDER BY source")]
    result = {"generated_at": datetime.now().astimezone().isoformat(), "sources": {}}
    for source in sources:
        event = con.execute("""SELECT count(*),sum(success),sum(duplicate_payload),max(observed_at)
            FROM capture_events WHERE source=?""", (source,)).fetchone()
        recent_events = con.execute("""SELECT success,error,observed_at FROM capture_events
            WHERE source=? ORDER BY observed_at DESC""", (source,)).fetchall()
        consecutive_failures = 0
        for success, _, _ in recent_events:
            if success: break
            consecutive_failures += 1
        payloads = con.execute("""SELECT first_observed_at,source_updated_at,raw_path,quality_json
            FROM payloads WHERE source=? ORDER BY first_observed_at""", (source,)).fetchall()
        intervals = []
        times = [datetime.fromisoformat(row[0]) for row in payloads]
        for left, right in zip(times, times[1:]):
            intervals.append((right - left).total_seconds() / 60)
        qualities = [json.loads(row[3]) for row in payloads]
        source_timestamp_count = sum(row[1] is not None for row in payloads)
        has_observations = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'"
        ).fetchone()
        observations = con.execute("""SELECT count(*),max(observed_at),
            sum(duplicate_payload) FROM observations WHERE source=?""", (source,)).fetchone() if has_observations else (event[1], event[3], event[2])
        latest_observation = con.execute("""SELECT source_updated_at FROM observations
            WHERE source=? ORDER BY observed_at DESC LIMIT 1""", (source,)).fetchone() if has_observations else None
        latest_at = observations[1] or event[3]
        gap_minutes = ((now - datetime.fromisoformat(latest_at).astimezone(timezone.utc)).total_seconds() / 60
                       if latest_at else None)
        expected = expected_minutes.get(source, 60)
        result["sources"][source] = {
            "capture_events": event[0], "successful_events": event[1],
            "duplicate_events": event[2], "latest_observed_at": event[3],
            "distinct_payloads": len(payloads),
            "observations": observations[0],
            "latest_observed_at": latest_at,
            "consecutive_failures": consecutive_failures,
            "last_error": recent_events[0][1] if recent_events and not recent_events[0][0] else None,
            "capture_gap_minutes": round(gap_minutes, 1) if gap_minutes is not None else None,
            "expected_interval_minutes": expected,
            "missing_capture_intervals": (max(0, int(gap_minutes // expected) - 1)
                                          if gap_minutes is not None else None),
            "gap_status": ("GAP_DETECTED" if gap_minutes is None or gap_minutes > expected * 2
                           else "ON_SCHEDULE"),
            "unchanged_observations": observations[2] or 0,
            "latest_source_updated_at": latest_observation[0] if latest_observation else None,
            "latest_record_count": qualities[-1]["records"] if qualities else 0,
            "latest_key_fields": qualities[-1]["key_fields"] if qualities else [],
            "all_payloads_quality_valid": all(item["valid"] for item in qualities),
            "raw_files_present": all((ROOT / row[2]).exists() for row in payloads),
            "source_timestamp_available": source_timestamp_count == len(payloads) and bool(payloads),
            "empirical_distinct_payload_interval_minutes": statistics.median(intervals) if intervals else None,
            "cadence_status": "UNVERIFIED",
            "content_change_interval_status": ("OBSERVED" if len(intervals) >= 2 else "INSUFFICIENT"),
        }
    integrity = con.execute("PRAGMA quick_check").fetchone()[0]
    con.close()
    result["capture_pipeline_readiness"] = (
        "READY_FOR_SCHEDULED_PILOT" if result["sources"] and
        all(item["all_payloads_quality_valid"] and item["raw_files_present"]
            for item in result["sources"].values()) else "NOT_READY")
    result["training_data_readiness"] = "NOT_READY"
    disk = shutil.disk_usage(database.parent)
    backups = sorted((database.parent / "backups").glob("capture_*.sqlite3"),
                     key=lambda item: item.stat().st_mtime, reverse=True)
    result["operations"] = {
        "database_integrity": integrity,
        "database_bytes": database.stat().st_size if database.exists() else 0,
        "database_wal_bytes": Path(str(database) + "-wal").stat().st_size if Path(str(database) + "-wal").exists() else 0,
        "database_storage_bytes": ((database.stat().st_size if database.exists() else 0) +
                                   (Path(str(database) + "-wal").stat().st_size if Path(str(database) + "-wal").exists() else 0)),
        "sqlite_journal_mode": "WAL",
        "latest_backup": (str(backups[0].relative_to(ROOT)) if backups else None),
        "disk_free_bytes": disk.free,
        "disk_total_bytes": disk.total,
        "disk_free_percent": round(disk.free / disk.total * 100, 2),
        "service_health": "NOT_EVALUATED_BY_OFFLINE_MONITOR",
    }
    return result


def main() -> None:
    status = build_status()
    target = CAPTURE / "quality_status.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
