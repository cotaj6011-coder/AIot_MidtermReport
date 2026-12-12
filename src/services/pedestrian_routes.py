"""Pedestrian routing with bounded shared cache and one request per second."""
import json
import os
import threading
import time
from collections import OrderedDict

import httpx


class PedestrianRouter:
    def __init__(self):
        self.url = os.getenv("TAICHUNG_WALK_ROUTE_URL", "https://valhalla1.openstreetmap.de/route")
        self.cache = OrderedDict()
        self.lock = threading.Lock()
        self.last_request = 0.0

    def __call__(self, lat, lng, destination_lat, destination_lng):
        key = (lat, lng, destination_lat, destination_lng)
        with self.lock:
            if key in self.cache:
                saved, result = self.cache[key]
                if time.monotonic()-saved < 86400: return result
            time.sleep(max(0, 1-(time.monotonic()-self.last_request)))
            self.last_request = time.monotonic()
            try:
                response = httpx.get(self.url, params={"json": json.dumps({
                    "locations": [{"lat": lat, "lon": lng}, {"lat": destination_lat, "lon": destination_lng}],
                    "costing": "pedestrian", "units": "kilometers"}, separators=(",", ":"))}, timeout=5)
                response.raise_for_status()
                summary = response.json()["trip"]["summary"]
                result = {"distance_km": summary["length"], "duration_minutes": round(summary["time"]/60, 1),
                          "provider": "Valhalla / OpenStreetMap", "evidence_class": "Estimated", "mode": "pedestrian"}
            except (httpx.HTTPError, ValueError, KeyError): return None
            self.cache[key] = (time.monotonic(), result)
            if len(self.cache) > 2000: self.cache.popitem(last=False)
            return result
