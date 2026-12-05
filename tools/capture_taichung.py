"""Resumable one-shot Taichung parking API capture.

Invoke from Task Scheduler/cron.  This module never starts a background loop.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.storage.taichung_sqlite import connect_database

CONFIG = ROOT / "config/taichung_sources.json"
DEFAULT_OUTPUT = ROOT / "data/taichung_capture"


class CaptureRunLock:
    """Cross-process atomic lock with bounded stale-lock recovery."""

    def __init__(self, path: Path, stale_seconds: int = 600):
        self.path = path
        self.stale_seconds = stale_seconds
        self.acquired = False

    def __enter__(self) -> "CaptureRunLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and time.time() - self.path.stat().st_mtime > self.stale_seconds:
            self.path.unlink(missing_ok=True)
        try:
            descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as error:
            raise RuntimeError("capture_already_running") from error
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"pid": os.getpid(), "started_at": datetime.now(timezone.utc).isoformat()}))
        self.acquired = True
        return self

    def __exit__(self, *_: object) -> None:
        if self.acquired:
            self.path.unlink(missing_ok=True)


def append_jsonl(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def records_from_payload(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("data", "Data", "result", "Result", "records", "Records"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
        return [payload]
    return []


def infer_source_updated_at(payload: object, records: list[dict]) -> str | None:
    candidates = ("DataCollectTime", "UpdateTime", "UpdateDate", "updated_at", "UpdateDateTime")
    values = []
    objects = ([payload] if isinstance(payload, dict) else []) + records[:5000]
    for item in objects:
        if not isinstance(item, dict):
            continue
        for key in candidates:
            value = item.get(key)
            if value not in (None, ""):
                values.append(str(value))
    return max(values) if values else None


def validate_payload(kind: str, payload: object) -> dict:
    records = records_from_payload(payload)
    flags: list[str] = []
    duplicate_keys = 0
    unknown_status = 0
    key_fields: list[str] = []
    if not records:
        flags.append("empty_or_unknown_payload_shape")
    if kind == "roadside_space" and records:
        required = {"Section_ID", "PS_ID", "status"}
        missing = required.difference(records[0])
        if missing:
            flags.append("missing_fields:" + ",".join(sorted(missing)))
        key_fields = ["Section_ID", "PS_ID"]
        keys = []
        for row in records:
            keys.append(tuple(str(row.get(key, "")) for key in key_fields))
            if str(row.get("status")) not in {"0", "1", "2"}:
                unknown_status += 1
        duplicate_keys = len(keys) - len(set(keys))
    elif kind == "offstreet_facility" and records:
        candidates = ("CarParkID", "ParkingLotID", "Parking_ID", "ID", "id")
        selected = next((key for key in candidates if key in records[0]), None)
        if selected:
            key_fields = [selected]
            keys = [str(row.get(selected, "")) for row in records]
            duplicate_keys = len(keys) - len(set(keys))
        else:
            flags.append("facility_unique_key_unverified")
        numeric_candidates = {"AvailableSpaces", "AvailableCar", "AvailableCarCount"}
        if not numeric_candidates.intersection(records[0]):
            flags.append("numeric_availability_unverified")
    if duplicate_keys:
        flags.append("duplicate_entity_keys")
    if unknown_status:
        flags.append("unknown_status_values")
    return {
        "valid": not any(flag.startswith(("empty_", "missing_fields")) for flag in flags),
        "records": len(records), "key_fields": key_fields,
        "duplicate_keys": duplicate_keys, "unknown_status": unknown_status,
        "flags": flags,
    }


def init_database(path: Path) -> sqlite3.Connection:
    con = connect_database(path)
    con.executescript("""
      CREATE TABLE IF NOT EXISTS payloads(
        source TEXT NOT NULL, sha256 TEXT NOT NULL, first_observed_at TEXT NOT NULL,
        source_updated_at TEXT, raw_path TEXT NOT NULL, bytes INTEGER NOT NULL,
        quality_json TEXT NOT NULL, PRIMARY KEY(source, sha256));
      CREATE TABLE IF NOT EXISTS capture_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL,
        observed_at TEXT NOT NULL, sha256 TEXT, http_status INTEGER,
        duplicate_payload INTEGER NOT NULL, success INTEGER NOT NULL,
        error TEXT, elapsed_seconds REAL NOT NULL);
      CREATE TABLE IF NOT EXISTS observations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL, observed_at TEXT NOT NULL, sha256 TEXT NOT NULL,
        source_updated_at TEXT, raw_path TEXT NOT NULL, quality_json TEXT NOT NULL,
        duplicate_payload INTEGER NOT NULL,
        UNIQUE(source, observed_at));
      CREATE INDEX IF NOT EXISTS idx_observations_source_time
        ON observations(source, observed_at DESC);
    """)
    con.execute("""INSERT OR IGNORE INTO observations(
        source,observed_at,sha256,source_updated_at,raw_path,quality_json,duplicate_payload)
        SELECT e.source,e.observed_at,e.sha256,p.source_updated_at,p.raw_path,p.quality_json,
               e.duplicate_payload
        FROM capture_events e JOIN payloads p
          ON p.source=e.source AND p.sha256=e.sha256
        WHERE e.success=1 AND e.sha256 IS NOT NULL""")
    con.commit()
    return con


def fetch_bytes(url: str, timeout: float) -> tuple[bytes, int, dict]:
    request = Request(url, headers={"User-Agent": "smart-parking-agent/0.2 (+academic capture)"})
    with urlopen(request, timeout=timeout) as response:
        status = int(response.status)
        if status != 200:
            raise RuntimeError(f"HTTP {status}")
        return response.read(), status, dict(response.headers.items())


def capture_source(name: str, spec: dict, output: Path, timeout: float = 20,
                   max_retries: int = 2) -> dict:
    observed_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    error: Exception | None = None
    raw = b""; status = 0; headers: dict = {}
    for attempt in range(max_retries + 1):
        try:
            raw, status, headers = fetch_bytes(spec["url"], timeout)
            error = None
            break
        except (HTTPError, URLError, TimeoutError, RuntimeError) as caught:
            error = caught
            if attempt < max_retries:
                time.sleep(2 ** attempt)
    con = init_database(output / "capture.sqlite3")
    if error is not None:
        result = {"source": name, "observed_at": observed_at, "success": False,
                  "error": f"{type(error).__name__}: {error}", "attempts": max_retries + 1}
        con.execute("INSERT INTO capture_events(source,observed_at,http_status,duplicate_payload,success,error,elapsed_seconds) VALUES(?,?,?,?,?,?,?)",
                    (name, observed_at, status, 0, 0, result["error"], time.perf_counter() - started))
        con.commit(); con.close()
        append_jsonl(output / "logs/capture.jsonl", result)
        append_jsonl(output / "alerts/alerts.jsonl", {**result, "alert_type": "fetch_failure"})
        return result
    digest = hashlib.sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8-sig"))
        records = records_from_payload(payload)
        quality = validate_payload(spec["kind"], payload)
        source_updated_at = infer_source_updated_at(payload, records)
        if source_updated_at is None:
            quality["flags"].append("source_timestamp_unavailable")
        parse_error = None
    except (UnicodeDecodeError, json.JSONDecodeError) as caught:
        payload = None; quality = {"valid": False, "records": 0, "key_fields": [],
            "duplicate_keys": 0, "unknown_status": 0, "flags": ["invalid_json"]}
        source_updated_at = None; parse_error = f"{type(caught).__name__}: {caught}"
    existing = con.execute("SELECT raw_path FROM payloads WHERE source=? AND sha256=?", (name, digest)).fetchone()
    duplicate = existing is not None
    if duplicate:
        raw_path = existing[0]
        con.execute("UPDATE payloads SET source_updated_at=coalesce(source_updated_at,?), quality_json=? WHERE source=? AND sha256=?",
                    (source_updated_at, json.dumps(quality, ensure_ascii=False), name, digest))
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y/%m/%d/%Y%m%dT%H%M%S.%fZ")
        target = output / "raw" / name / f"{stamp}_{digest[:12]}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".json.partial")
        temporary.write_bytes(raw); temporary.replace(target)
        raw_path = str(target.relative_to(ROOT))
        con.execute("INSERT INTO payloads VALUES(?,?,?,?,?,?,?)", (name, digest, observed_at,
                    source_updated_at, raw_path, len(raw), json.dumps(quality, ensure_ascii=False)))
    success = parse_error is None
    con.execute("INSERT INTO capture_events(source,observed_at,sha256,http_status,duplicate_payload,success,error,elapsed_seconds) VALUES(?,?,?,?,?,?,?,?)",
                (name, observed_at, digest, status, int(duplicate), int(success), parse_error, time.perf_counter() - started))
    if success:
        con.execute("""INSERT INTO observations(
            source,observed_at,sha256,source_updated_at,raw_path,quality_json,duplicate_payload)
            VALUES(?,?,?,?,?,?,?)""", (name, observed_at, digest, source_updated_at, raw_path,
            json.dumps(quality, ensure_ascii=False), int(duplicate)))
    con.commit(); con.close()
    result = {"source": name, "observed_at": observed_at, "source_updated_at": source_updated_at,
              "success": success, "http_status": status, "sha256": digest, "bytes": len(raw),
              "duplicate_payload": duplicate, "raw_path": raw_path, "quality": quality,
              "etag": headers.get("ETag"), "last_modified": headers.get("Last-Modified")}
    append_jsonl(output / "logs/capture.jsonl", result)
    if not quality["valid"] or quality["flags"]:
        append_jsonl(output / "alerts/alerts.jsonl", {**result, "alert_type": "quality_warning"})
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["roadside", "offstreet", "all"], default="all")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--max-retries", type=int, default=2)
    args = parser.parse_args()
    sources = json.loads(CONFIG.read_text(encoding="utf-8"))
    names = list(sources) if args.source == "all" else [args.source]
    try:
        with CaptureRunLock(args.output / ".capture.lock"):
            results = [capture_source(name, sources[name], args.output, args.timeout, args.max_retries) for name in names]
    except RuntimeError as error:
        event = {"observed_at": datetime.now(timezone.utc).isoformat(), "success": False,
                 "error": str(error), "alert_type": "duplicate_run_suppressed"}
        append_jsonl(args.output / "alerts/alerts.jsonl", event)
        print(json.dumps(event, ensure_ascii=False, indent=2))
        raise SystemExit(2) from error
    report = {"captured_at": datetime.now(timezone.utc).isoformat(), "results": results,
              "long_running_service_started": False}
    report_path = args.output / "latest_capture_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not all(item["success"] for item in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
