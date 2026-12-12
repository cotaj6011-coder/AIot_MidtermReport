"""Join official fee records by unique exact name; never fuzzy-match parking lots."""
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx
from src.connectors.taichung_snapshot import TaichungSnapshotConnector
from src.domain_rules.taichung_constraints import hourly_fee

ROOT = Path(__file__).resolve().parents[1]
URL = "https://newdatacenter.taichung.gov.tw/api/v1/no-auth/resource.download?rid=749611a2-a008-45b8-a5cf-59f7f1895e4e"
ROADSIDE_POLICY = {
    "source": "臺中市公有停車場收費自治條例／臺中市停管處一般路段基準",
    "business_hours": {
        "value": "08:00–20:00（一般路段；差別或週日免收費依現場告示）",
        "evidence_class": "Estimated",
    },
    "fees": {
        "car": {
            "value": 20,
            "evidence_class": "Estimated",
            "raw_text": "臺中市路邊一般汽車格基準 20 元/時（差別／累進路段依現場告示牌為準）",
            "unit": "TWD/hour",
        },
        "motorcycle": {
            "value": 20,
            "evidence_class": "Estimated",
            "raw_text": "臺中市路邊收費機車格基準 20 元/次（依現場告示牌為準）",
            "unit": "TWD/hour",
        },
    },
}


def update() -> dict:
    response = httpx.get(URL, timeout=30)
    response.raise_for_status()
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig").lstrip("\ufeff"))))
    counts = Counter(row["停車場名稱"].strip() for row in rows)
    by_name = {row["停車場名稱"].strip(): row for row in rows if counts[row["停車場名稱"].strip()] == 1}
    snapshot = TaichungSnapshotConnector(ROOT).fetch("offstreet")
    entries = {}
    for parking in snapshot.records:
        name = parking.get("Position", "").strip()
        if name not in by_name: continue
        row = by_name[name]
        entries[f"offstreet:{parking['ID']}"] = {"name": name, "address": row["地址"],
            "fees": {v: hourly_fee(row["收費資訊"], v) for v in ("car", "motorcycle")}}
    result = {"source": "https://data.gov.tw/dataset/116052", "url": URL,
              "retrieved_at": datetime.now(timezone.utc).isoformat(), "sha256": hashlib.sha256(response.content).hexdigest(),
              "join_policy": "unique exact official parking name", "roadside_policy": ROADSIDE_POLICY, "entries": entries}
    (ROOT / "config/taichung_fee_catalog.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"fee_rows": len(rows), "joined": len(entries), "numeric_car_rates": sum(x["fees"]["car"]["value"] is not None for x in entries.values())}))
    return result


if __name__ == "__main__": update()
