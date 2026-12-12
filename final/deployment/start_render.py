"""Adapt Render's hostname and port to the existing fixed-snapshot launcher."""
from __future__ import annotations

import os
import sys


def main() -> None:
    hostname = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    os.environ["TAICHUNG_ALLOWED_HOSTS"] = ",".join([hostname, "localhost", "127.0.0.1"])
    os.environ["TAICHUNG_DEPLOYMENT_MODE"] = "public"
    os.environ.setdefault("TAICHUNG_LIVE_REFRESH", "1")
    sys.argv = [sys.argv[0], "--host", "0.0.0.0", "--port", os.getenv("PORT", "10000")]
    from start_demo import main as start_demo
    start_demo()


if __name__ == "__main__":
    main()
