from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import field
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from src.connectors.taichung_snapshot import TaichungSnapshotConnector
from tools.capture_taichung import capture_source


@dataclass(frozen=True)
class RefreshPolicy:
    freshness_minutes: int = 30
    source_freshness_minutes: dict[str, int] = field(default_factory=dict)
    status_cache_ttl_seconds: int = 10
    minimum_refresh_interval_seconds: int = 300
    source_minimum_refresh_interval_seconds: dict[str, int] = field(default_factory=dict)
    maximum_requests_per_source_per_hour: int = 12
    request_timeout_seconds: int = 30
    maximum_retries: int = 2
    single_flight_wait_seconds: int = 105
    circuit_breaker_failure_threshold: int = 3
    circuit_breaker_cooldown_seconds: int = 300


class TaichungRefreshCoordinator:
    """Safely refresh stale persisted snapshots without running a background loop."""

    def __init__(self, root: Path, database: Path, output: Path, policy: RefreshPolicy,
                 capture: Callable[..., dict] = capture_source,
                 now: Callable[[], datetime] | None = None):
        self.root = root
        self.database = database
        self.output = output
        self.policy = policy
        self.capture = capture
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.sources = json.loads((root / "config/taichung_sources.json").read_text(encoding="utf-8"))
        self._lock = threading.Lock()
        self._inflight: dict[str, threading.Event] = {}
        self._last_result: dict[str, dict] = {}
        self._cache: dict[str, tuple[datetime, dict]] = {}
        self._failures: dict[str, tuple[int, datetime | None]] = {}

    @classmethod
    def from_project(cls, root: Path) -> "TaichungRefreshCoordinator":
        raw = json.loads((root / "config/taichung_refresh_policy.json").read_text(encoding="utf-8"))
        return cls(root, root / "data/taichung_capture/capture.sqlite3",
                   root / "data/taichung_capture", RefreshPolicy(**raw))

    def ensure_fresh(self, sources: list[str], force: bool = False) -> dict:
        return {
            "requested_at": self.now().isoformat(),
            "force_requested": force,
            "sources": {source: self._ensure_source(source, force) for source in sources},
        }

    def _ensure_source(self, source: str, force: bool) -> dict:
        now = self.now().astimezone(timezone.utc)
        cached = self._cache.get(source)
        if not force and cached and (now - cached[0]).total_seconds() < self.policy.status_cache_ttl_seconds:
            return {**cached[1], "cache": "TTL_HIT"}
        status = self._snapshot_status(source, now)
        if status["fresh"] and not force:
            result = {**status, "action": "use_valid_snapshot", "network_request": False}
            self._cache[source] = (now, result)
            return result
        allowed, reason = self._request_allowed(source, now)
        if not allowed:
            return {**status, "action": "refresh_suppressed", "reason": reason,
                    "network_request": False}

        with self._lock:
            event = self._inflight.get(source)
            if event is None:
                event = threading.Event()
                self._inflight[source] = event
                owner = True
            else:
                owner = False
        if not owner:
            completed = event.wait(self.policy.single_flight_wait_seconds)
            joined = self._last_result.get(source, {**status, "action": "refresh_wait_timeout",
                                                       "network_request": False})
            return {**joined, "single_flight": "JOINED", "wait_completed": completed}

        try:
            result = self.capture(source, self.sources[source], self.output,
                                  timeout=self.policy.request_timeout_seconds,
                                  max_retries=self.policy.maximum_retries)
            valid = bool(result.get("success") and result.get("quality", {}).get("valid"))
            if valid:
                refreshed = self._snapshot_status(source, self.now().astimezone(timezone.utc))
                outcome = {**refreshed, "action": "refreshed", "network_request": True,
                           "content_changed": not result.get("duplicate_payload", False),
                           "source_updated_at": result.get("source_updated_at"),
                           "source_freshness": "VERIFIED" if result.get("source_updated_at") else "UNVERIFIED"}
                self._failures[source] = (0, None)
                self._cache[source] = (self.now().astimezone(timezone.utc), outcome)
            else:
                count, _ = self._failures.get(source, (0, None))
                count += 1
                opened = self.now().astimezone(timezone.utc) if count >= self.policy.circuit_breaker_failure_threshold else None
                self._failures[source] = (count, opened)
                outcome = {**status, "action": "refresh_failed", "network_request": True,
                           "reason": result.get("error") or "capture_quality_invalid",
                           "consecutive_failures": count}
            self._last_result[source] = outcome
            return {**outcome, "single_flight": "OWNER"}
        finally:
            with self._lock:
                self._inflight.pop(source, None)
                event.set()

    def _snapshot_status(self, source: str, now: datetime) -> dict:
        try:
            snapshot = TaichungSnapshotConnector(self.root, self.database).fetch(source)
        except (LookupError, OSError, sqlite3.Error, ValueError) as error:
            return {"source": source, "fresh": False, "capture_age_minutes": None,
                    "captured_at": None, "source_updated_at": None,
                    "source_freshness": "UNVERIFIED", "reason": type(error).__name__}
        age = max(0.0, (now - snapshot.observed_at.astimezone(timezone.utc)).total_seconds() / 60)
        return {"source": source, "fresh": bool(snapshot.quality.get("valid")) and age <= self.policy.source_freshness_minutes.get(source, self.policy.freshness_minutes),
                "capture_age_minutes": round(age, 2), "captured_at": snapshot.observed_at.isoformat(),
                "source_updated_at": snapshot.source_updated_at,
                "source_freshness": "VERIFIED" if snapshot.source_updated_at else "UNVERIFIED",
                "content_sha256": snapshot.sha256}

    def _request_allowed(self, source: str, now: datetime) -> tuple[bool, str | None]:
        failures, opened_at = self._failures.get(source, (0, None))
        if failures >= self.policy.circuit_breaker_failure_threshold and opened_at:
            if (now - opened_at).total_seconds() < self.policy.circuit_breaker_cooldown_seconds:
                return False, "circuit_breaker_open"
            self._failures[source] = (0, None)
        if not self.database.exists():
            return True, None
        con = sqlite3.connect(self.database)
        try:
            rows = con.execute("SELECT observed_at FROM capture_events WHERE source=? ORDER BY observed_at DESC",
                               (source,)).fetchall()
        except sqlite3.Error:
            return True, None
        finally:
            con.close()
        times = [datetime.fromisoformat(row[0]).astimezone(timezone.utc) for row in rows]
        minimum_interval = self.policy.source_minimum_refresh_interval_seconds.get(
            source, self.policy.minimum_refresh_interval_seconds)
        if times and (now - times[0]).total_seconds() < minimum_interval:
            return False, "minimum_refresh_interval"
        hourly_jobs = sum(value >= now - timedelta(hours=1) for value in times)
        maximum_http_attempts = hourly_jobs * (self.policy.maximum_retries + 1)
        if maximum_http_attempts >= self.policy.maximum_requests_per_source_per_hour:
            return False, "hourly_rate_limit"
        return True, None
