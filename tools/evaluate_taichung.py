"""Arrival-observation matching, held-out Top-k comparisons and agent ablations."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.agent.taichung_mvp import TaichungInformationAgent, ToolSpec
from src.connectors.taichung_snapshot import Snapshot
from src.domain_rules.taichung_ranking import haversine_km
from src.services.taichung_prediction import features, interpolate, tree_predict
from tools.train_taichung import DATA, OUTPUT, build_observations

ROOT = Path(__file__).resolve().parents[1]
DESTINATIONS = {"city_hall": (24.1618,120.6466), "station": (24.137,120.686),
                "nchu": (24.121,120.675), "fengchia": (24.179,120.645), "park": (24.145,120.684)}


def match_arrival(observations: pd.DataFrame, entity: str, target: pd.Timestamp):
    rows = observations[(observations.entity_key == entity) & (observations.observed_at >= target)
                        & (observations.observed_at <= target+pd.Timedelta(minutes=10))].sort_values("observed_at")
    if rows.empty: return None
    row = rows.iloc[0]
    return {"observed_at": row.observed_at.isoformat(), "available": int(row.available), "sha256": row.sha256}


def evaluate_logged_predictions(frame: pd.DataFrame) -> dict:
    path = ROOT / "logs/phase4_agent_decisions.jsonl"
    rows = []; seen = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            decision = json.loads(line)
            for rank, item in enumerate(decision.get("recommendations", []), 1):
                prediction = item.get("future_availability", {})
                if prediction.get("status") != "EXPERIMENTAL": continue
                target = pd.Timestamp(prediction["target_time"])
                key = (decision["query_id"], item["entity_key"], target.isoformat())
                if key in seen: continue
                seen.add(key)
                truth = match_arrival(frame, item["entity_key"].removeprefix("roadside:"), target)
                pending = target+pd.Timedelta(minutes=10) > frame.observed_at.max()
                rows.append({"query_id": key[0], "entity_key": key[1], "rank": rank, "target_time": key[2],
                             "prediction": prediction["predicted_available_spaces"], "full_probability": prediction["full_probability"],
                             "match_status": "matched" if truth else "pending" if pending else "missing", "ground_truth": truth})
    result = {"definition": "first valid capture from arrival to arrival+10min; missing is never zero", "rows": rows,
              "matched": sum(r["match_status"] == "matched" for r in rows), "pending": sum(r["match_status"] == "pending" for r in rows),
              "missing": sum(r["match_status"] == "missing" for r in rows)}
    (DATA / "arrival_validation.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return {k:v for k,v in result.items() if k != "rows"}


def heldout_topk(frame: pd.DataFrame) -> dict:
    artifact = json.loads((OUTPUT / "portable_model.json").read_text(encoding="utf-8"))
    training = json.loads((DATA / "training_report.json").read_text(encoding="utf-8"))
    end = pd.Timestamp(training["validation_end"])
    times = frame.loc[frame.observed_at > end, "observed_at"].drop_duplicates().sort_values().iloc[::6]
    totals = defaultdict(lambda: {"queries":0,"resolved":0,"success":0,"unknown":0,"selected":0,"matched":0})
    query_count = 0
    for horizon in (30,60):
        model = artifact["horizons"][str(horizon)]
        labels = pd.read_parquet(DATA / f"heldout_predictions_{horizon}.parquet")
        label_lookup = {(str(row.entity_key), row.observed_at): float(row.target) for row in labels.itertuples()}
        for observed in times:
            current = frame[frame.observed_at == observed]
            current = current.assign(risk=[interpolate(tree_predict(model["risk"], features(row.available,row.total,observed.to_pydatetime(),horizon)),
                                                      model["calibration"]["x"],model["calibration"]["y"]) for row in current.itertuples()])
            for destination,(lat,lng) in DESTINATIONS.items():
                candidates = []
                for row in current.itertuples():
                    distance = haversine_km(lat,lng,row.latitude,row.longitude)
                    if distance > 1: continue
                    score = .7*(1-distance)+.3*row.available/row.total-.2
                    candidates.append({"id":str(row.entity_key),"distance":distance,"observed_score":score,"agent_score":score-.3*row.risk,
                                       "risk":row.risk,"truth":label_lookup.get((str(row.entity_key),observed))})
                if not candidates: continue
                query_count += 1
                variants = {"fixed_nearest": sorted(candidates,key=lambda r:(r["distance"],r["id"])),
                            "agent_without_prediction": sorted(candidates,key=lambda r:(-r["observed_score"],r["distance"],r["id"])),
                            "agent_with_risk": sorted(candidates,key=lambda r:(-r["agent_score"],r["distance"],r["id"]))}
                for variant, ranked in variants.items():
                    for k in (1,3,5):
                        selected = ranked[:k]; matched = [r for r in selected if r["truth"] is not None]
                        success = any(r["truth"] > 0 for r in matched)
                        resolved = success or len(matched) == len(selected)
                        metric = totals[f"{horizon}/{variant}/top{k}"]
                        metric["queries"] += 1; metric["resolved"] += resolved; metric["success"] += success
                        metric["unknown"] += not resolved; metric["selected"] += len(selected); metric["matched"] += len(matched)
    metrics = {key:{**value,"success_rate_resolved":value["success"]/value["resolved"] if value["resolved"] else None,
                   "success_rate_lower_bound":value["success"]/value["queries"],"label_coverage":value["matched"]/value["selected"]} for key,value in totals.items()}
    result = {"queries":query_count,"destinations":DESTINATIONS,"time_sampling":"every sixth held-out capture", "radius_km":1,
              "definition":"Top-k has at least one section with observed available>0 at arrival; not actual driver success",
              "missing_policy":"success if one known positive; failure only if all selected are matched zero; otherwise unknown",
              "model_selection":"train/calibration/validation before all evaluated captures", "metrics":metrics}
    (DATA / "topk_comparison.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result


def failure_ablations() -> dict:
    now = datetime(2026,12,5,tzinfo=timezone.utc)
    records = ({"Section_ID":"S1","PS_type":"0","Lat":"24.14","Lng":"120.67","status":"0"},)
    query = {"destination":{"label":"controlled","lat":24.14,"lng":120.67}}
    outcomes = []
    for case in ("healthy","transient_roadside","permanent_roadside","stale_roadside","all_failed"):
        for variant in ("agent","without_retry","fixed_fail_fast","without_quality_gate"):
            calls = defaultdict(int)
            def road():
                calls["road"] += 1
                if case in {"permanent_roadside","all_failed"} or (case == "transient_roadside" and calls["road"] == 1): raise TimeoutError()
                return Snapshot("roadside",now-timedelta(minutes=60 if case == "stale_roadside" else 1),None,"fixture","fixture",{"valid":True},records)
            def off():
                calls["off"] += 1
                if case == "all_failed": raise TimeoutError()
                return Snapshot("offstreet",now-timedelta(minutes=1),None,"fixture","fixture",{"valid":True},
                                ({"ID":"P1","Lat":"24.14","Lng":"120.67","TotalCar":"10","AvailableCarRGB":"G"},))
            registry = {"road":ToolSpec("road","roadside","test",road),"off":ToolSpec("off","offstreet","test",off)}
            if variant == "fixed_fail_fast":
                try:
                    first,second = road(),off()
                    registry = {"road":ToolSpec("road","roadside","test",lambda:first),"off":ToolSpec("off","offstreet","test",lambda:second)}
                except TimeoutError:
                    outcomes.append({"case":case,"variant":variant,"status":"failed","candidates":0,"calls":dict(calls),"stale_recommended":False});continue
            agent = TaichungInformationAgent(registry,max_retries=0 if variant == "without_retry" else 1,
                                             max_capture_age_minutes=9999 if variant == "without_quality_gate" else 30)
            result = agent.run(query,now)
            outcomes.append({"case":case,"variant":variant,"status":result.status,"candidates":len(result.recommendations),
                             "calls":dict(calls),"stale_recommended":case == "stale_roadside" and any(r["source_type"] == "roadside" for r in result.recommendations)})
    report = {"design":"same deterministic injected source conditions; behavior comparison, not real-world uptime", "outcomes":outcomes}
    (DATA / "agent_ablations.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--logged-only',action='store_true',help='refresh observations and match issued predictions only')
    args = parser.parse_args()
    observations = build_observations() if args.logged_only else pd.read_parquet(DATA / "sections.parquet")
    print(json.dumps(evaluate_logged_predictions(observations),indent=2))
    if not args.logged_only:
        report = heldout_topk(observations)
        print(json.dumps({"queries":report["queries"],"metrics":report["metrics"]},indent=2))
        print(f"controlled ablations: {len(failure_ablations()['outcomes'])}")
