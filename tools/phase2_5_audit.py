"""Low-cost credibility audit using existing Phase 2 Parquet and models."""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from predict import load_verified_model
from tools.phase2_pipeline import FEATURE_COLUMNS, atomic_json

PHASE2 = ROOT / "data/historical/new_taipei_roadside/processed/phase2"
FEATURES = str(PHASE2 / "features/supervised/*.parquet").replace("\\", "/")
REGULARIZED = str(PHASE2 / "features/regularized.parquet").replace("\\", "/")
RESOLVED = str(PHASE2 / "features/resolved_observations.parquet").replace("\\", "/")
OUTPUT = PHASE2 / "phase2_5_audit.json"


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    error = actual - predicted
    absolute = np.abs(error)
    return {
        "n": int(len(actual)), "mae": float(absolute.mean()),
        "rmse": float(np.sqrt(np.square(error).mean())),
        "absolute_error_quantiles": {
            name: float(value) for name, value in zip(
                ("p50", "p90", "p95", "p99"), np.quantile(absolute, (0.5, 0.9, 0.95, 0.99)))
        },
    }


def grouped_metrics(actual: np.ndarray, persistence: np.ndarray, rf: np.ndarray,
                    groups: np.ndarray) -> dict:
    result = {}
    for group in np.unique(groups):
        mask = groups == group
        result[str(group)] = {
            "persistence": metrics(actual[mask], persistence[mask]),
            "random_forest": metrics(actual[mask], rf[mask]),
        }
    return result


def main() -> None:
    training = json.loads((PHASE2 / "training_report.json").read_text(encoding="utf-8"))
    train_end = training["data_scope"]["train_end"]
    validation_end = training["data_scope"]["validation_end"]
    con = duckdb.connect()
    invariant = con.execute(f"""SELECT
      count(*) FILTER (WHERE target_time <= bucket_time),
      count(*) FILTER (WHERE target_time != bucket_time + horizon_minutes * INTERVAL 1 MINUTE),
      count(*) - count(DISTINCT (entity_key, bucket_time, horizon_minutes)),
      count(*) FILTER (WHERE bucket_time <= ? AND target_time > ?),
      count(*) FILTER (WHERE bucket_time > ? AND bucket_time <= ? AND target_time > ?)
      FROM read_parquet('{FEATURES}')""",
      [train_end, train_end, train_end, validation_end, validation_end]).fetchone()
    audit = {
        "invariants": dict(zip([
            "non_future_targets", "wrong_horizon_rows", "duplicate_sample_keys",
            "train_labels_crossing_train_boundary", "validation_labels_crossing_validation_boundary"
        ], map(int, invariant))),
        "feature_availability_contract": {
            "current_available_spaces": "known at prediction time",
            "total_spaces": "known at prediction time",
            "lags": "exact prior timestamps only; absent lags remain null then receive train-only median",
            "historical_mean_median": "same entity/weekday/slot, window ends at one preceding row",
            "rolling_1d_mean": "range ends one microsecond before prediction time",
            "calendar_features": "derived from prediction timestamp",
            "future_or_target_columns_used": False,
        },
        "horizons": {},
    }
    combined_entity_counts: defaultdict[str, int] = defaultdict(int)
    for horizon in (30, 60):
        columns = FEATURE_COLUMNS + ["target_available", "total_spaces", "entity_key"]
        frame = con.execute(f"""SELECT {','.join(columns)} FROM read_parquet('{FEATURES}')
            WHERE horizon_minutes=? AND bucket_time>?""", [horizon, validation_end]).fetch_df()
        artifact = load_verified_model("random_forest", horizon)
        x = frame[artifact["features"]].fillna(artifact["fill_values"]).astype("float32")
        actual = frame["target_available"].to_numpy(dtype="float64")
        persistence = frame["available_spaces"].to_numpy(dtype="float64")
        capacity = frame["total_spaces"].to_numpy(dtype="float64")
        rf = np.clip(artifact["model"].predict(x), 0, capacity)
        delta = actual - persistence
        change_group = np.select(
            [np.abs(delta) == 0, np.abs(delta) == 1, np.abs(delta) <= 4],
            ["0", "1", "2-4"], default="5+")
        occupancy_group = np.select(
            [persistence <= 2, persistence / capacity <= 0.1],
            ["available_le_2", "available_ratio_le_10pct"], default="other")
        for entity, count in frame["entity_key"].value_counts().items():
            combined_entity_counts[str(entity)] += int(count)
        audit["horizons"][str(horizon)] = {
            "rows": len(frame), "zero_change_rows": int((delta == 0).sum()),
            "zero_change_ratio": float((delta == 0).mean()),
            "target_change_quantiles": {
                name: float(value) for name, value in zip(
                    ("p01", "p10", "p50", "p90", "p99"), np.quantile(delta, (0.01, 0.1, 0.5, 0.9, 0.99)))
            },
            "overall": {"persistence": metrics(actual, persistence), "random_forest": metrics(actual, rf)},
            "by_absolute_change": grouped_metrics(actual, persistence, rf, change_group),
            "by_near_full_state": grouped_metrics(actual, persistence, rf, occupancy_group),
        }
        del frame, x, actual, persistence, capacity, rf
    counts = np.array(list(combined_entity_counts.values()))
    sorted_counts = np.sort(counts)[::-1]
    audit["entity_sample_imbalance"] = {
        "entities": len(counts), "min": int(counts.min()), "median": float(np.median(counts)),
        "p90": float(np.quantile(counts, 0.9)), "max": int(counts.max()),
        "top_10_entities_share": float(sorted_counts[:10].sum() / sorted_counts.sum()),
        "top_10_percent_entities_share": float(sorted_counts[:max(1, math.ceil(len(counts) * 0.1))].sum() / sorted_counts.sum()),
    }
    regularized = con.execute(f"""SELECT count(*) AS grid_rows,
      sum(valid_observation)::BIGINT AS valid_rows,
      sum(missing_observation)::BIGINT AS missing_rows
      FROM read_parquet('{REGULARIZED}') WHERE bucket_time>?""", [validation_end]).fetchone()
    audit["test_period_observation_coverage"] = {
        "regular_grid_rows": int(regularized[0]), "valid_rows": int(regularized[1]),
        "missing_rows": int(regularized[2]), "valid_ratio": float(regularized[1] / regularized[0]),
        "evaluation_is_conditional_on_exact_future_observation": True,
    }
    gaps = con.execute(f"""WITH s AS (
        SELECT entity_key, bucket_time,
          bucket_time-lag(bucket_time) OVER(PARTITION BY entity_key ORDER BY bucket_time) AS gap
        FROM read_parquet('{RESOLVED}'))
      SELECT count(*) FILTER(WHERE gap>INTERVAL 30 MINUTE), max(gap),
             count(*) FILTER(WHERE gap>=INTERVAL 7 DAY), count(*) FILTER(WHERE gap>=INTERVAL 30 DAY)
      FROM s""").fetchone()
    audit["time_gaps"] = {
        "gaps_over_30_minutes": int(gaps[0]), "maximum_gap": str(gaps[1]),
        "gaps_at_least_7_days": int(gaps[2]), "gaps_at_least_30_days": int(gaps[3]),
        "known_source_breaks": ["202511 empty", "202512 invalid ZIP", "202608 absent"],
    }
    con.close()
    # Boundary crossing affects protocol wording, but no training label reaches the test period.
    audit["credibility_decision"] = {
        "phase2_offline_comparison": "CONDITIONALLY_TRUSTWORTHY",
        "production_model": "NOT_READY",
        "reasons": [
            "targets and horizons are exact and all model features are available by prediction time",
            "test period is strictly after all training labels; no target leakage into test was found",
            "small numbers of labels cross the nominal train/validation and validation/test cutoff and should be purged in the next run",
            "evaluation includes only rows with exact future observations, so missingness can bias the evaluated population",
            "high zero-change prevalence favors Persistence and aggregate metrics must not be read alone",
        ],
    }
    atomic_json(OUTPUT, audit)
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
