from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from src.storage.taichung_sqlite import connect_database


@dataclass(frozen=True)
class Snapshot:
    source: str
    observed_at: datetime
    source_updated_at: str | None
    raw_path: str
    sha256: str
    quality: dict
    records: tuple[dict, ...]


class TaichungSnapshotConnector:
    """Read the latest persisted official snapshot; never calls the network."""

    def __init__(self, project_root: Path, database: Path | None = None):
        self.root = project_root
        self.database = database or project_root / "data/taichung_capture/capture.sqlite3"

    def fetch(self, source: str) -> Snapshot:
        con = connect_database(self.database)
        try:
            has_observations = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'"
            ).fetchone()
            if has_observations:
                row = con.execute("""SELECT observed_at,source_updated_at,raw_path,sha256,quality_json
                    FROM observations WHERE source=? ORDER BY observed_at DESC LIMIT 1""", (source,)).fetchone()
            else:
                row = con.execute("""SELECT first_observed_at,source_updated_at,raw_path,sha256,quality_json
                    FROM payloads WHERE source=? ORDER BY first_observed_at DESC LIMIT 1""", (source,)).fetchone()
        finally:
            con.close()
        if row is None:
            raise LookupError(f"no persisted snapshot for {source}")
        raw_path = self.root / row[2]
        payload = json.loads(raw_path.read_text(encoding="utf-8-sig"))
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise ValueError(f"unsupported {source} payload shape")
        return Snapshot(source, datetime.fromisoformat(row[0]), row[1], row[2], row[3],
                        json.loads(row[4]), tuple(payload))

