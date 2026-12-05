from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent import TaichungInformationAgent, ToolSpec
from src.connectors import TaichungSnapshotConnector

def build_agent(decision_log: Path | None = None) -> tuple[TaichungInformationAgent, TaichungSnapshotConnector]:
    connector = TaichungSnapshotConnector(ROOT)
    registry = {
        "taichung_roadside_snapshot": ToolSpec("taichung_roadside_snapshot", "roadside", "observed curb-space status",
                                                lambda: connector.fetch("roadside")),
        "taichung_offstreet_snapshot": ToolSpec("taichung_offstreet_snapshot", "offstreet", "observed facility color status",
                                                 lambda: connector.fetch("offstreet")),
    }
    return TaichungInformationAgent(registry, decision_log), connector


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query", help="JSON object or natural-language query containing coordinates")
    group.add_argument("--query-file", type=Path, help="UTF-8 JSON query file")
    parser.add_argument("--decision-log", type=Path, default=ROOT / "data/taichung_agent/logs/decisions.jsonl")
    parser.add_argument("--replay-at-snapshot", action="store_true",
                        help="Offline reproducibility only: evaluate at latest persisted capture time, not current time")
    args = parser.parse_args()
    if args.query_file:
        query = json.loads(args.query_file.read_text(encoding="utf-8"))
    else:
        try: query = json.loads(args.query)
        except json.JSONDecodeError: query = args.query
    agent, connector = build_agent(args.decision_log)
    now = None
    if args.replay_at_snapshot:
        now = max(connector.fetch("roadside").observed_at, connector.fetch("offstreet").observed_at).astimezone(timezone.utc)
    result = agent.run(query, now)
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
