"""Create a consistent SQLite backup using the online backup API."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.storage.taichung_sqlite import connect_database

DATABASE = ROOT / "data/taichung_capture/capture.sqlite3"
BACKUPS = ROOT / "data/taichung_capture/backups"


def create_backup(database: Path = DATABASE, output: Path = BACKUPS,
                  retain: int = 7) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"capture_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
    source = connect_database(database)
    destination = sqlite3.connect(target)
    try:
        source.execute("PRAGMA wal_checkpoint(PASSIVE)")
        source.backup(destination)
        if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("backup integrity_check failed")
    finally:
        destination.close(); source.close()
    backups = sorted(output.glob("capture_*.sqlite3"), key=lambda item: item.stat().st_mtime,
                     reverse=True)
    for old in backups[max(1, retain):]:
        old.unlink()
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retain", type=int, default=7)
    args = parser.parse_args()
    print(create_backup(retain=max(1, args.retain)).relative_to(ROOT))


if __name__ == "__main__":
    main()
