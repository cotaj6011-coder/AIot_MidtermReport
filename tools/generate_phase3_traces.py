from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from tools.run_taichung_agent import ROOT, build_agent


def main() -> None:
    agent, connector = build_agent(None)
    replay_time = max(connector.fetch("roadside").observed_at, connector.fetch("offstreet").observed_at)
    scenarios = [
        {"name": "roadside_near_coordinate", "query": {"destination": {"label": "API 路邊樣本座標", "lat": 24.142631, "lng": 120.679689},
            "radius_km": 0.6, "parking_type": "roadside", "max_walk_km": 0.5, "top_k": 3}},
        {"name": "offstreet_with_unknown_budget", "query": {"destination": {"label": "API 路外樣本座標", "lat": 24.1384048, "lng": 120.642014},
            "radius_km": 1.0, "parking_type": "offstreet", "max_budget": 50, "top_k": 3}},
        {"name": "multi_source_dynamic_selection", "query": {"destination": {"label": "跨來源座標查詢", "lat": 24.14, "lng": 120.67},
            "radius_km": 5.0, "parking_type": "any", "max_walk_km": 3.0, "top_k": 5}},
    ]
    output = {"mode": "offline_snapshot_replay", "replay_time": replay_time.isoformat(), "scenarios": []}
    for scenario in scenarios:
        result = agent.run(scenario["query"], replay_time)
        output["scenarios"].append({**scenario, "result": asdict(result)})
    target = ROOT / "examples/phase3_traces.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
