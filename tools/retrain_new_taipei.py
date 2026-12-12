"""Purged retraining with bounded-memory fitting and full held-out evaluation.

The fit uses a seeded reservoir sample because the desktop has limited free RAM.
Sampling is reported explicitly. Every eligible test row is scored in batches.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from collections import defaultdict
from pathlib import Path

import duckdb
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from threadpoolctl import threadpool_limits

from tools.phase2_pipeline import FEATURE_COLUMNS, FEATURES

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "models/new_taipei/purged"
REPORTS = ROOT / "data/historical/new_taipei_roadside/processed/phase2/purged"


def run():
    OUTPUT.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(config={"memory_limit": "256MB", "threads": 2})
    source = (FEATURES / "supervised/*.parquet").as_posix()
    con.execute(f"CREATE VIEW samples AS SELECT * FROM read_parquet('{source}')")
    train_end, val_end = con.execute("SELECT quantile_disc(bucket_time,.6),quantile_disc(bucket_time,.8) FROM (SELECT DISTINCT bucket_time FROM samples)").fetchone()
    counts = con.execute("""SELECT count(*) FILTER (WHERE bucket_time<=? AND target_time<=?),
        count(*) FILTER (WHERE bucket_time<=? AND target_time>?),
        count(*) FILTER (WHERE bucket_time>? AND bucket_time<=? AND target_time<=?),
        count(*) FILTER (WHERE bucket_time>? AND bucket_time<=? AND target_time>?),
        count(*) FILTER (WHERE bucket_time>?) FROM samples""",
        [train_end,train_end,train_end,train_end,train_end,val_end,val_end,train_end,val_end,val_end,val_end]).fetchone()
    report = {"split": "global chronological 60/20/20 with target-time purging", "train_end": str(train_end), "validation_end": str(val_end),
              "eligible_train_rows": counts[0], "purged_train_labels": counts[1], "eligible_validation_rows": counts[2],
              "purged_validation_labels": counts[3], "full_test_rows": counts[4],
              "fit_sampling": "seeded reservoir, at most 500000 train and 100000 validation rows per horizon; full test evaluation", "horizons": {}}
    registry = {"created_by": "tools/retrain_new_taipei.py", "trusted_local_artifacts": {}}
    cols = ",".join(FEATURE_COLUMNS + ["target_available"])
    for horizon in (30, 60):
        def sample(where, params, size):
            return con.execute(f"SELECT * FROM (SELECT {cols} FROM samples WHERE horizon_minutes=? AND {where}) USING SAMPLE reservoir({size} ROWS) REPEATABLE(42)", [horizon,*params]).fetch_df()
        train = sample("bucket_time<=? AND target_time<=?", [train_end, train_end], 500000)
        validation = sample("bucket_time>? AND bucket_time<=? AND target_time<=?", [train_end,val_end,val_end], 100000)
        medians = train[FEATURE_COLUMNS].median().fillna(0).to_dict()
        def matrix(frame): return frame[FEATURE_COLUMNS].fillna(medians).to_numpy(dtype=np.float32)
        xt, xv = matrix(train), matrix(validation)
        models = {"random_forest": RandomForestRegressor(n_estimators=8, max_depth=14, min_samples_leaf=20, max_features=.8, n_jobs=1, random_state=42),
                  "hist_gradient_boosting": HistGradientBoostingRegressor(max_iter=250, learning_rate=.08, max_leaf_nodes=31, l2_regularization=1, random_state=42, early_stopping=True)}
        validation_scores = {"persistence": float(mean_absolute_error(validation.target_available, validation.available_spaces))}
        fit_times = {}
        print(f"fitting +{horizon}; train={len(train)}, validation={len(validation)}", flush=True)
        for name, model in models.items():
            started = time.perf_counter()
            with threadpool_limits(limits=2):
                if name == "hist_gradient_boosting": model.fit(xt, train.target_available.to_numpy(), X_val=xv, y_val=validation.target_available.to_numpy())
                else: model.fit(xt, train.target_available.to_numpy())
                prediction = model.predict(xv)
            fit_times[name] = time.perf_counter()-started
            validation_scores[name] = float(mean_absolute_error(validation.target_available, prediction))
            path = OUTPUT / f"{name}_{horizon}.joblib"
            joblib.dump({"model": model, "features": FEATURE_COLUMNS, "fill_values": medians, "horizon_minutes": horizon,
                         "trusted_local_artifact": True, "trained_by": "tools/retrain_new_taipei.py", "train_end": str(train_end)}, path)
            registry["trusted_local_artifacts"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            print(f"fit {name} {fit_times[name]:.1f}s", flush=True)
        ntrain, nval = len(train), len(validation)
        del train, validation, xt, xv
        sums = defaultdict(lambda: [0, 0.0, 0.0])
        reader = con.execute(f"SELECT {cols} FROM samples WHERE horizon_minutes=? AND bucket_time>?", [horizon,val_end]).fetch_record_batch(50000)
        for batch in reader:
            frame = batch.to_pandas(); x = matrix(frame); y = frame.target_available.to_numpy()
            predictions = {"persistence": frame.available_spaces.to_numpy(),
                "historical_mean": frame.historical_mean.fillna(frame.available_spaces).to_numpy(),
                "historical_median": frame.historical_median.fillna(frame.available_spaces).to_numpy()}
            with threadpool_limits(limits=2):
                predictions.update({name:model.predict(x) for name,model in models.items()})
            for name, predicted in predictions.items():
                errors = y-np.clip(predicted,0,frame.total_spaces.to_numpy())
                sums[name][0] += len(y); sums[name][1] += float(np.abs(errors).sum()); sums[name][2] += float(np.square(errors).sum())
        report["horizons"][str(horizon)] = {"fit_train_rows": ntrain, "fit_validation_rows": nval, "fit_seconds": fit_times,
            "validation_mae": validation_scores, "selected_by_validation": min(validation_scores,key=validation_scores.get),
            "test_metrics": {name:{"n": n,"mae":absolute/n,"rmse":math.sqrt(squared/n)} for name,(n,absolute,squared) in sums.items()}}
        (REPORTS / "training_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(f"evaluated +{horizon}: {sums['persistence'][0]} test rows",flush=True)
    (OUTPUT / "model_registry.json").write_text(json.dumps(registry,indent=2),encoding="utf-8")
    con.close(); print(json.dumps(report,indent=2),flush=True)


if __name__ == "__main__": run()
