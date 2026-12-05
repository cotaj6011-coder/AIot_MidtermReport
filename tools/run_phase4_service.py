"""Run the localhost Phase 4 service as the Task Scheduler-owned process."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import uvicorn


ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = ROOT / "logs" / "phase4_service.log"
sys.path.insert(0, str(ROOT))


def main() -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        encoding="utf-8",
        force=True,
    )
    uvicorn.run(
        "web.backend.app:app",
        host="127.0.0.1",
        port=8000,
        access_log=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
