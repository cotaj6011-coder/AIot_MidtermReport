"""Freeze read-only final-report evidence; never capture, refresh, or train."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import sqlite3
import sys
import time
import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUTPUT = ROOT / "final/evidence"
DATABASE = ROOT / "data/taichung_capture/capture.sqlite3"
HISTORICAL = ROOT / "data/historical/new_taipei_roadside/processed"
TAIPEI = ZoneInfo("Asia/Taipei")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def local_time(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(TAIPEI)


def file_provenance(path: Path) -> dict:
    return {"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def capture_evidence(cutoff: datetime) -> tuple[dict, list[dict], dict]:
    """Read all source metadata in one SQLite transaction using mode=ro."""
    con = sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("BEGIN")
    events = [dict(row) for row in con.execute("SELECT * FROM capture_events ORDER BY observed_at")]
    observations = [dict(row) for row in con.execute("SELECT * FROM observations ORDER BY observed_at")]
    payloads = [dict(row) for row in con.execute("SELECT * FROM payloads ORDER BY first_observed_at")]
    integrity = con.execute("PRAGMA quick_check").fetchone()[0]
    con.close()
    events = [row for row in events if local_time(row["observed_at"]) <= cutoff]
    observations = [row for row in observations if local_time(row["observed_at"]) <= cutoff]
    payloads = [row for row in payloads if local_time(row["first_observed_at"]) <= cutoff]
    daily = []
    sources = {}
    latest = {}
    for source in sorted({row["source"] for row in events}):
        source_events = [row for row in events if row["source"] == source]
        source_observations = [row for row in observations if row["source"] == source]
        source_payloads = [row for row in payloads if row["source"] == source]
        last = source_observations[-1]
        latest[source] = last
        qualities = [json.loads(row["quality_json"]) for row in source_payloads]
        observation_qualities = [json.loads(row["quality_json"]) for row in source_observations]
        valid_slots_by_day: dict = defaultdict(set)
        first_day = local_time(source_events[0]["observed_at"]).date()
        last_day = cutoff.date()
        interval = 10 if source == "roadside" else 1440
        slots_by_day: dict = defaultdict(set)
        observations_by_day = Counter()
        events_by_day = Counter()
        successes_by_day = Counter()
        for row in source_observations:
            instant = local_time(row["observed_at"])
            slots_by_day[instant.date()].add((instant.hour * 60 + instant.minute) // interval)
            if json.loads(row["quality_json"])["valid"]:
                valid_slots_by_day[instant.date()].add((instant.hour * 60 + instant.minute) // interval)
            observations_by_day[instant.date()] += 1
        for row in source_events:
            day = local_time(row["observed_at"]).date()
            events_by_day[day] += 1
            successes_by_day[day] += int(row["success"])
        day = first_day
        while day <= last_day:
            start = datetime.combine(day, datetime.min.time(), tzinfo=TAIPEI)
            end = min(start + timedelta(days=1), cutoff)
            expected = max(1, math.ceil((end - start).total_seconds() / (interval * 60)))
            filled = len(slots_by_day[day])
            daily.append({"source": source, "date": day.isoformat(), "expected_interval_minutes": interval,
                          "events": events_by_day[day], "successful_events": successes_by_day[day],
                          "observations": observations_by_day[day], "occupied_time_slots": filled,
                          "expected_slots_by_cutoff": expected, "capture_slot_coverage": filled / expected,
                          "qa_valid_time_slots": len(valid_slots_by_day[day]),
                          "qa_valid_slot_coverage": len(valid_slots_by_day[day]) / expected,
                          "is_boundary_day": day in {first_day, last_day}})
            day += timedelta(days=1)
        complete = [row for row in daily if row["source"] == source and not row["is_boundary_day"]]
        scheduled_window = [row for row in complete if row["date"] >= "2026-11-12"]
        missing_raw = [row["raw_path"] for row in source_payloads if not (ROOT / row["raw_path"]).is_file()]
        last_quality = json.loads(last["quality_json"])
        gap = (cutoff - local_time(last["observed_at"])).total_seconds() / 60
        successes = [row for row in source_events if row["success"]]
        failed_tail = 0
        for event in reversed(source_events):
            if event["success"]:
                break
            failed_tail += 1
        sources[source] = {
            "capture_events": len(source_events), "successful_events": len(successes),
            "failed_events": len(source_events) - len(successes),
            "duplicate_events": sum(int(row["duplicate_payload"]) for row in source_events),
            "observations": len(source_observations), "distinct_payloads": len(source_payloads),
            "qa_valid_observations": sum(bool(q["valid"]) for q in observation_qualities),
            "qa_invalid_observations": sum(not q["valid"] for q in observation_qualities),
            "qa_invalid_observation_details": [
                {"observed_at_taipei": local_time(row["observed_at"]).isoformat(), "quality": quality}
                for row, quality in zip(source_observations, observation_qualities) if not quality["valid"]
            ],
            "observation_record_occurrences": sum(q["records"] for q in observation_qualities),
            "qa_valid_record_occurrences": sum(q["records"] for q in observation_qualities if q["valid"]),
            "distinct_payload_record_occurrences": sum(q["records"] for q in qualities),
            "raw_payload_bytes": sum(row["bytes"] for row in source_payloads),
            "first_observed_at_taipei": local_time(source_observations[0]["observed_at"]).isoformat(),
            "last_success_at_taipei": local_time(successes[-1]["observed_at"]).isoformat(),
            "last_observed_at_taipei": local_time(last["observed_at"]).isoformat(),
            "last_capture_age_minutes": gap,
            "expected_interval_minutes": interval,
            "consecutive_failures": failed_tail,
            "capture_gap_status": "GAP_DETECTED" if gap > 2 * interval else "ON_SCHEDULE",
            "latest_record_count": last_quality["records"], "latest_quality": last_quality,
            "all_payloads_quality_valid": all(q["valid"] for q in qualities),
            "source_timestamp_present_payloads": sum(row["source_updated_at"] is not None for row in source_payloads),
            "source_freshness": "UNVERIFIED", "missing_raw_file_count": len(missing_raw),
            "missing_raw_files": missing_raw,
            "complete_calendar_days": len(complete),
            "complete_day_slot_coverage": (sum(r["occupied_time_slots"] for r in complete) /
                                           sum(r["expected_slots_by_cutoff"] for r in complete)) if complete else None,
            "selected_complete_day_window": {
                "start": scheduled_window[0]["date"] if scheduled_window else None,
                "end": scheduled_window[-1]["date"] if scheduled_window else None,
                "selection_basis": "Reporting window starts 2026-11-12 as specified for this final audit; all earlier days remain in CSV.",
                "days": len(scheduled_window),
                "occupied_time_slots": sum(r["occupied_time_slots"] for r in scheduled_window),
                "qa_valid_time_slots": sum(r["qa_valid_time_slots"] for r in scheduled_window),
                "expected_slots": sum(r["expected_slots_by_cutoff"] for r in scheduled_window),
                "capture_slot_coverage": (sum(r["occupied_time_slots"] for r in scheduled_window) /
                                          sum(r["expected_slots_by_cutoff"] for r in scheduled_window)) if scheduled_window else None,
                "qa_valid_slot_coverage": (sum(r["qa_valid_time_slots"] for r in scheduled_window) /
                                           sum(r["expected_slots_by_cutoff"] for r in scheduled_window)) if scheduled_window else None,
            },
            "latest_payload": {"path": last["raw_path"].replace("\\", "/"), "sha256": last["sha256"]},
        }
    result = {
        "database": DATABASE.relative_to(ROOT).as_posix(), "connection_mode": "ro",
        "transaction_consistent": True, "quick_check": integrity,
        "sources": sources,
        "counting_contract": "An observation is one successful source response, not one parking space. "
                             "Record occurrences repeat entities across captures; they are not unique spaces. "
                             "Distinct payloads remove identical JSON content only.",
        "coverage_contract": "Local calendar-day capture-slot coverage: at least one persisted observation "
                             "per 10-minute roadside slot or daily offstreet slot. Current day includes elapsed "
                             "partial slot; first/current boundary days excluded from complete-day aggregate. "
                             "This is scheduler capture coverage, not entity coverage, source freshness, or SLA.",
    }
    return result, daily, latest


def historical_evidence() -> tuple[dict, list[dict], list[dict]]:
    quality = read_json(HISTORICAL / "data_quality_report.json")
    feature = read_json(HISTORICAL / "phase2/feature_report.json")
    training = read_json(HISTORICAL / "phase2/training_report.json")
    audit = read_json(HISTORICAL / "phase2/phase2_5_audit.json")
    with (HISTORICAL / "phase2/model_metrics.csv").open(encoding="utf-8-sig", newline="") as handle:
        metrics = [row for row in csv.DictReader(handle) if row["scope"] in {"overall", "horizon"}]
    strata = []
    for horizon, data in audit["horizons"].items():
        for dimension in ("by_absolute_change", "by_near_full_state"):
            for group, models in data[dimension].items():
                for model, values in models.items():
                    strata.append({"horizon_minutes": int(horizon), "dimension": dimension, "group": group,
                                   "model": model, "n": values["n"], "mae": values["mae"], "rmse": values["rmse"]})
    result = {
        "raw_jsonl_files": quality["files"], "raw_record_occurrences": quality["lines"],
        "raw_bytes": quality["bytes"], "invalid_json": quality["invalid_json"],
        "first_source_time_taipei": local_time(quality["timestamp_min"]).isoformat(),
        "last_source_time_taipei": local_time(quality["timestamp_max"]).isoformat(),
        "features": feature, "training": training,
        "invariants": audit["invariants"],
        "zero_change_ratio": {h: v["zero_change_ratio"] for h, v in audit["horizons"].items()},
        "test_period_observation_coverage": audit["test_period_observation_coverage"],
        "time_gaps": audit["time_gaps"], "credibility_decision": audit["credibility_decision"],
        "reporting_limitations": [
            "New Taipei offline experiment; not evidence of Taichung predictive performance.",
            "Persistence has the best overall MAE; Random Forest only improves RMSE.",
            "Evaluation requires an exact future bucket observation, so results are conditional on observed pairs.",
            "Train/validation labels cross nominal split boundaries; reserved validation was not used for fitting/tuning. "
            "No claim of a purged training split is made.",
            "Bucket timestamps are floored and each bucket retains its last observation. Horizons refer to next "
            "one/two 30-minute buckets, not a validated real-time observed_at cutoff and exact arrival horizon.",
            "Supervised samples, regularized grid rows, and raw observations are alternative/derived representations; do not add counts.",
            "Existing model metrics and audit files are preserved; no retraining or fresh model performance run was performed.",
        ],
    }
    return result, metrics, strata


def replay_evidence(latest: dict) -> dict:
    """Run API -> agent -> frozen persisted snapshots without a network or database write."""
    from fastapi.testclient import TestClient
    from src.connectors.taichung_snapshot import Snapshot
    import web.backend.app as api

    (OUTPUT / "replay_decisions.jsonl").write_text("", encoding="utf-8")
    snapshots = {}
    for source, row in latest.items():
        raw_path = ROOT / row["raw_path"]
        raw = raw_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"snapshot hash mismatch: {source}")
        snapshots[source] = Snapshot(source, datetime.fromisoformat(row["observed_at"]), row["source_updated_at"],
                                     row["raw_path"], row["sha256"], json.loads(row["quality_json"]),
                                     tuple(json.loads(raw.decode("utf-8-sig"))))

    class FrozenConnector:
        def __init__(self, *args, **kwargs):
            pass

        def fetch(self, source):
            return snapshots[source]

    original_agent = api.TaichungInformationAgent

    class EvidenceAgent(original_agent):
        def __init__(self, registry, decision_log=None, **kwargs):
            super().__init__(registry, OUTPUT / "replay_decisions.jsonl", **kwargs)

    common = {"destination": {"label": "Taichung City Hall", "lat": 24.1618, "lng": 120.6466},
              "radius_km": 1.5, "max_walk_km": 1.5, "parking_type": "any", "top_k": 5,
              "replay_at_snapshot": True, "refresh_if_stale": False}
    scenarios = [
        ("roadside_observed", {"parking_type": "roadside"}),
        ("multiple_sources", {}),
        ("offstreet_current_replay_contract", {"parking_type": "offstreet"}),
        ("unknown_budget_retained", {"parking_type": "roadside", "max_budget": 40}),
        ("known_fee_required", {"max_budget": 40, "require_known_fee": True}),
        ("empty_radius", {"radius_km": 0.00001, "max_walk_km": 0.00001}),
        ("invalid_radius", {"radius_km": 0}),
    ]
    clock = max(item.observed_at for item in snapshots.values())
    results = []
    with patch.object(api, "TaichungSnapshotConnector", FrozenConnector), \
         patch.object(api, "TaichungInformationAgent", EvidenceAgent), \
         patch.object(api.REFRESH_COORDINATOR, "ensure_fresh", side_effect=AssertionError("external refresh prohibited")):
        client = TestClient(api.app)
        for name, overrides in scenarios:
            request = {**common, **overrides}
            started = time.perf_counter()
            response = client.post("/api/agent/query", json=request)
            elapsed = time.perf_counter() - started
            body = response.json()
            results.append({"scenario": name, "request": request, "http_status": response.status_code,
                            "elapsed_seconds": elapsed, "response": body})
        with patch.object(api, "_snapshot_replay_time", return_value=clock + timedelta(minutes=31)):
            started = time.perf_counter()
            response = client.post("/api/agent/query", json={**common, "parking_type": "roadside"})
            results.append({"scenario": "stale_snapshot_rejected", "request": {**common, "parking_type": "roadside"},
                            "http_status": response.status_code, "elapsed_seconds": time.perf_counter() - started,
                            "simulated_replay_clock": (clock + timedelta(minutes=31)).isoformat(),
                            "response": response.json()})
    expected = {"roadside_observed": "ok", "multiple_sources": "ok", "offstreet_current_replay_contract": "no_candidates",
                "unknown_budget_retained": "ok", "known_fee_required": "no_candidates", "empty_radius": "no_candidates",
                "invalid_radius": "validation_error", "stale_snapshot_rejected": "no_candidates"}
    for row in results:
        row["expected_status"] = expected[row["scenario"]]
        row["behavior_check_passed"] = (
            row["response"].get("status", "validation_error") == row["expected_status"] and
            row["http_status"] == (422 if row["scenario"] == "invalid_radius" else 200))
    return {
        "mode": "fixed_snapshot_api_replay", "replay_time_taipei": clock.astimezone(TAIPEI).isoformat(),
        "snapshot_manifest": {source: {"sha256": item.sha256, "raw_path": item.raw_path.replace("\\", "/"),
                                        "observed_at": item.observed_at.isoformat(), "records": len(item.records)}
                              for source, item in snapshots.items()},
        "measurement_contract": "In-process FastAPI TestClient request through actual agent/ranking logic; "
                                "snapshot connector replaced by fixed verified persisted snapshots, refresh prohibited. "
                                "Times include API/agent work but exclude network and SQLite/raw file I/O. One run per case; "
                                "not p95, production latency, real-world Top-k success, or arrival availability.",
        "scenarios": results,
    }


def create_figures(metrics: list[dict], daily: list[dict], historical: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    target = OUTPUT / "figures"
    target.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "savefig.facecolor": "white"})
    models = [("persistence", "Persistence"), ("random_forest", "Random Forest"),
              ("hist_gradient_boosting", "HistGradientBoosting"), ("historical_mean", "Historical Mean"),
              ("historical_median", "Historical Median")]
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    x = np.arange(len(models))
    for offset, horizon, color in [(-0.18, "30", "#126C75"), (0.18, "60", "#E38E46")]:
        values = [float(next(row["mae"] for row in metrics if row["scope"] == "horizon" and
                            row["group"] == horizon and row["model"] == model)) for model, _ in models]
        bars = ax.bar(x + offset, values, width=0.34, label=f"{horizon}-minute bucket horizon", color=color)
        ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
    ax.set_xticks(x, [label for _, label in models])
    ax.set_ylabel("Mean absolute error (parking spaces)")
    ax.set_title("New Taipei: shared held-out sample comparison")
    ax.legend(frameon=False)
    ax.set_ylim(0, 3.1)
    ax.text(0, -0.22, "Observed-pair evaluation; Persistence has the lowest MAE. Not a Taichung performance claim.",
            transform=ax.transAxes, fontsize=9, color="#444444")
    fig.subplots_adjust(bottom=0.25)
    for suffix in ("png", "svg"):
        fig.savefig(target / f"model_mae.{suffix}", dpi=180, bbox_inches="tight")
    plt.close(fig)

    rows = [row for row in daily if row["source"] == "roadside"]
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    ax.bar([row["date"][5:] for row in rows], [100 * row["capture_slot_coverage"] for row in rows],
           color=["#A8B7BB" if row["is_boundary_day"] else "#126C75" for row in rows])
    ax.set_ylabel("Capture-slot coverage (%)")
    ax.set_xlabel("Local calendar date (Asia/Taipei)")
    ax.set_title("Taichung roadside: persisted capture coverage by day")
    ax.tick_params(axis="x", labelrotation=60, labelsize=8)
    ax.set_ylim(0, 105)
    ax.text(0, -0.39, "One observation per 10-minute slot; grey = boundary day. Not source freshness or entity coverage.",
            transform=ax.transAxes, fontsize=9, color="#444444")
    fig.subplots_adjust(bottom=0.32)
    for suffix in ("png", "svg"):
        fig.savefig(target / f"capture_coverage.{suffix}", dpi=180, bbox_inches="tight")
    plt.close(fig)

    coverage = historical["test_period_observation_coverage"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bars = ax.bar(["Observed grid slots", "Missing grid slots"],
                  [coverage["valid_rows"] / 1e6, coverage["missing_rows"] / 1e6], color=["#126C75", "#A8B7BB"])
    ax.bar_label(bars, fmt="%.3f M", padding=4)
    ax.set_ylim(0, 6)
    ax.set_ylabel("Entity-time slots (millions)")
    ax.set_title(f"New Taipei test-period observation coverage: {coverage['valid_ratio']:.2%}")
    ax.text(0, -0.23, "Model evaluation additionally requires an observed future bucket; missingness may bias results.",
            transform=ax.transAxes, fontsize=8.5)
    fig.subplots_adjust(bottom=0.22)
    for suffix in ("png", "svg"):
        fig.savefig(target / f"observation_coverage.{suffix}", dpi=180, bbox_inches="tight")
    plt.close(fig)


def generate(cutoff: datetime | None = None) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(TAIPEI)
    cutoff = cutoff.astimezone(TAIPEI) if cutoff else generated_at
    capture, daily, latest = capture_evidence(cutoff)
    historical, metrics, strata = historical_evidence()
    summary = {"schema_version": 1, "generated_at_taipei": generated_at.isoformat(), "data_cutoff_taipei": cutoff.isoformat(),
               "scope": "Existing persisted data only; no external fetch, training, or data modification.",
               "taichung_capture": capture, "new_taipei_experiment": historical}
    write_json(OUTPUT / "summary.json", summary)
    write_csv(OUTPUT / "daily_capture_coverage.csv", daily)
    write_csv(OUTPUT / "new_taipei_metrics.csv", metrics)
    write_csv(OUTPUT / "new_taipei_stratified_metrics.csv", strata)
    sources = [HISTORICAL / name for name in ["data_quality_report.json", "integration_manifest.json", "source_inventory.json",
               "phase2/feature_report.json", "phase2/training_report.json", "phase2/model_metrics.csv", "phase2/phase2_5_audit.json"]]
    sources += [ROOT / "models/new_taipei/phase2/model_registry.json", ROOT / "config/taichung_capture_pilot.json",
                ROOT / "config/taichung_quality_policy.json", ROOT / "data/taichung_capture/dataset_policy_evidence.json",
                ROOT / "tools/final_evidence.py", ROOT / "web/backend/app.py", ROOT / "src/agent/taichung_mvp.py",
                ROOT / "src/domain_rules/taichung_ranking.py", ROOT / "tools/phase2_pipeline.py"]
    write_json(OUTPUT / "provenance.json", {"generated_at_taipei": generated_at.isoformat(), "data_cutoff_taipei": cutoff.isoformat(),
               "files": [file_provenance(p) for p in sources],
               "dataset_policy": read_json(ROOT / "data/taichung_capture/dataset_policy_evidence.json"),
               "note": "Policy metadata is a prior recorded check, not a new web verification. Live SQLite uses one read transaction; "
                       "no byte hash is assigned to a concurrently scheduled database. Latest replay payload hashes are verified separately."})
    replay = replay_evidence(latest)
    write_json(OUTPUT / "replay_results.json", replay)
    write_csv(OUTPUT / "replay_summary.csv", [{"scenario": row["scenario"], "http_status": row["http_status"],
               "status": row["response"].get("status", "validation_error"),
               "recommendations": len(row["response"].get("recommendations", [])),
               "elapsed_seconds": row["elapsed_seconds"], "trace_steps": len(row["response"].get("trace", [])),
               "behavior_check_passed": row["behavior_check_passed"]}
              for row in replay["scenarios"]])
    create_figures(metrics, daily, historical)
    print(json.dumps({"generated_at_taipei": generated_at.isoformat(), "data_cutoff_taipei": cutoff.isoformat(), "sources": capture["sources"],
                      "replay": [{"scenario": r["scenario"], "status": r["response"].get("status", "validation_error")}
                                 for r in replay["scenarios"]]}, ensure_ascii=False, indent=2))


def run_python_validation() -> None:
    """Run existing tests while guarding production data and routing API decision logs."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    import src.storage.taichung_sqlite as storage
    original_connect = sqlite3.connect
    original_storage_connect = storage.connect_database

    def guarded_sqlite(database, *args, **kwargs):
        if isinstance(database, (str, Path)) and not str(database).startswith("file:") and Path(database).resolve() == DATABASE:
            kwargs["uri"] = True
            return original_connect(DATABASE.as_uri() + "?mode=ro", *args, **kwargs)
        return original_connect(database, *args, **kwargs)

    def guarded_storage(path, timeout_seconds=30):
        if Path(path).resolve() == DATABASE:
            return original_connect(DATABASE.as_uri() + "?mode=ro", uri=True, timeout=timeout_seconds)
        return original_storage_connect(path, timeout_seconds)

    started_at = datetime.now(TAIPEI).isoformat()
    (OUTPUT / "test_api_decisions.jsonl").write_text("", encoding="utf-8")
    started = time.perf_counter()
    stream = io.StringIO()
    with patch.object(sqlite3, "connect", guarded_sqlite), patch.object(storage, "connect_database", guarded_storage):
        import web.backend.app as api
        original_agent = api.TaichungInformationAgent

        class ValidationAgent(original_agent):
            def __init__(self, registry, decision_log=None, **kwargs):
                super().__init__(registry, OUTPUT / "test_api_decisions.jsonl", **kwargs)

        with patch.object(api, "TaichungInformationAgent", ValidationAgent):
            suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test*.py")
            result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    elapsed = time.perf_counter() - started
    (OUTPUT / "python_tests.log").write_text(stream.getvalue(), encoding="utf-8")
    report = {"started_at_taipei": started_at, "elapsed_seconds": elapsed,
              "command_equivalent": "python -m unittest discover -s tests -v",
              "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
              "skipped": len(result.skipped), "successful": result.wasSuccessful(),
              "guard": "Production capture DB forced mode=ro; API decision log redirected to final/evidence. "
                       "Existing test code unchanged; temporary fixture databases keep their normal behavior."}
    write_json(OUTPUT / "python_tests.json", report)
    print(stream.getvalue())
    print(json.dumps(report, indent=2))
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["snapshot", "python-tests"])
    parser.add_argument("--cutoff", help="Inclusive ISO-8601 cutoff for the fixed persisted-data audit")
    args = parser.parse_args()
    if args.action == "snapshot":
        generate(datetime.fromisoformat(args.cutoff) if args.cutoff else None)
    else:
        run_python_validation()
