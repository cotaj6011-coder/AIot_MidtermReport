"""Generate deterministic Phase 4 API evidence from persisted snapshots."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from web.backend.app import app

BASE = {
    "destination": {"label": "臺中市政府", "lat": 24.1618, "lng": 120.6466},
    "radius_km": 1.5,
    "max_walk_km": 1.5,
    "top_k": 5,
}


def main() -> None:
    client = TestClient(app)
    scenarios = {}
    for name, extra in {
        "offline_replay_any": {"parking_type": "any", "replay_at_snapshot": True},
        "current_stale_rejection": {"parking_type": "any", "replay_at_snapshot": False},
        "unknown_fee_no_candidate": {"parking_type": "roadside", "max_budget": 40,
                                     "require_known_fee": True, "replay_at_snapshot": True},
    }.items():
        response = client.post("/api/agent/query", json={**BASE, **extra})
        response.raise_for_status()
        scenarios[name] = response.json()
    target = ROOT / "examples/phase4_api_traces.json"
    target.write_text(json.dumps(scenarios, ensure_ascii=False, indent=2), encoding="utf-8")
    print(target.relative_to(ROOT))


if __name__ == "__main__":
    main()
