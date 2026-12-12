"""Start the existing app with bundled snapshots and external refresh disabled."""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from initialize_demo import initialize


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    live = os.getenv("TAICHUNG_LIVE_REFRESH", "0") == "1"
    if not live or not (ROOT / "data/taichung_capture/capture.sqlite3").exists(): initialize()
    import uvicorn
    from web.backend.app import app, REFRESH_COORDINATOR
    # Use the existing quota mechanism: no capture request can be admitted.
    if not live:
        REFRESH_COORDINATOR.policy = replace(REFRESH_COORDINATOR.policy, maximum_requests_per_source_per_hour=0)
    print("REFRESH ON QUERY" if live else "FIXED SNAPSHOT DEMO", flush=True)
    uvicorn.run(app, host=args.host, port=args.port, access_log=False)


if __name__ == "__main__":
    main()
