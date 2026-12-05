"""Install the bundled two-observation replay database into an extracted release."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = Path(__file__).resolve().parent / "demo_data"


def initialize(root: Path = ROOT) -> dict:
    manifest = json.loads((BUNDLE / "snapshot_manifest.json").read_text(encoding="utf-8"))
    database = root / "data/taichung_capture/capture.sqlite3"
    expected = {(row["source"], row["sha256"], row["observed_at"]) for row in manifest["snapshots"]}
    if database.exists():
        con = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
        try:
            actual = set(con.execute("SELECT source,sha256,observed_at FROM observations"))
        finally:
            con.close()
        if actual != expected:
            raise RuntimeError("Existing capture database is not this demo bundle; use a freshly extracted release directory. No data was overwritten.")
        return {"status": "existing_demo_unchanged", "observations": len(actual)}
    for item in manifest["snapshots"]:
        source = BUNDLE / item["bundle_file"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Bundled snapshot hash mismatch: {item['source']}")
        destination = root / item["runtime_raw_path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    database.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BUNDLE / "capture.sqlite3", database)
    return {"status": "initialized_fixed_snapshot_demo", "observations": 2,
            "data_cutoff_taipei": manifest["data_cutoff_taipei"]}


if __name__ == "__main__":
    print(json.dumps(initialize(), ensure_ascii=False, indent=2))
