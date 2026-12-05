"""Apply the declared log retention policy; dry-run unless --apply is supplied."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "data/taichung_capture"


def retain_jsonl(path: Path, days: int, apply: bool = False) -> dict:
    if not path.exists():
        return {"path": str(path.relative_to(ROOT)), "kept": 0, "expired": 0, "applied": False}
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    kept: list[str] = []
    expired = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
            stamp = value.get("observed_at") or value.get("captured_at")
            old = bool(stamp and datetime.fromisoformat(stamp).astimezone(timezone.utc) < cutoff)
        except (json.JSONDecodeError, TypeError, ValueError):
            old = False
        if old: expired += 1
        else: kept.append(line)
    if apply and expired:
        temporary = path.with_suffix(path.suffix + ".partial")
        temporary.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
        temporary.replace(path)
    return {"path": str(path.relative_to(ROOT)), "kept": len(kept),
            "expired": expired, "applied": bool(apply and expired)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    results = [retain_jsonl(CAPTURE / "logs/capture.jsonl", 90, args.apply),
               retain_jsonl(CAPTURE / "alerts/alerts.jsonl", 180, args.apply)]
    print(json.dumps({"mode": "APPLY" if args.apply else "DRY_RUN", "results": results},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
