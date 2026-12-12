"""Train and evaluate portable models on captured Taichung observations only."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, mean_absolute_error, mean_squared_error, recall_score
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from src.services.taichung_prediction import features

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/taichung_capture/analysis"
OUTPUT = ROOT / "models/taichung"


def build_observations() -> pd.DataFrame:
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ROOT / "data/taichung_capture/capture.sqlite3")
    rows = con.execute("SELECT observed_at, raw_path, sha256, quality_json FROM observations WHERE source='roadside' ORDER BY observed_at").fetchall()
    con.close()
    signature = hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
    cache, manifest = DATA / "sections.parquet", DATA / "sections_manifest.json"
    if cache.exists() and manifest.exists() and json.loads(manifest.read_text())["signature"] == signature:
        return pd.read_parquet(cache)
    records = []; previous_hash = None; groups = None
    for index, (observed, raw_path, sha, quality) in enumerate(rows):
        if not json.loads(quality).get("valid"): continue
        if sha != previous_hash:
            groups = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])
            for row in json.loads((ROOT / raw_path).read_text(encoding="utf-8-sig")):
                if str(row.get("PS_type")) != "0": continue
                status = str(row.get("status"))
                if status not in {"0", "1", "2"}: continue
                item = groups[str(row["Section_ID"])]
                item[0] += status == "0"; item[1] += 1; item[2] += status == "2"
                item[3] += float(row["Lat"]); item[4] += float(row["Lng"])
            previous_hash = sha
        for entity, (available, total, fault, lat, lng) in groups.items():
            if fault: continue  # Faulty sensors are not occupancy labels.
            records.append((entity, observed, available, total, lat/total, lng/total, sha))
        if index % 500 == 0: print(f"aggregate {index}/{len(rows)}", flush=True)
    frame = pd.DataFrame(records, columns=["entity_key", "observed_at", "available", "total", "latitude", "longitude", "sha256"])
    frame["observed_at"] = pd.to_datetime(frame.observed_at, utc=True)
    frame.to_parquet(cache, index=False)
    manifest.write_text(json.dumps({"signature": signature, "captures": len(rows), "rows": len(frame)}, indent=2))
    return frame


def pair_targets(frame: pd.DataFrame, horizon: int) -> pd.DataFrame:
    parts = []
    for _, group in frame.groupby("entity_key", sort=False):
        group = group.sort_values("observed_at").reset_index(drop=True)
        desired = group.observed_at + pd.Timedelta(minutes=horizon)
        indices = group.observed_at.searchsorted(desired)
        valid = indices < len(group)
        indices = np.minimum(indices, len(group)-1)
        target = group.iloc[indices].reset_index(drop=True)
        # First valid observation at or after arrival, with at most ten minutes delay.
        valid &= (target.observed_at - desired).between(pd.Timedelta(0), pd.Timedelta(minutes=10)).to_numpy()
        paired = group.assign(target_at=target.observed_at, target=target.available, target_total=target.total, horizon=horizon)
        valid &= (paired.total == paired.target_total).to_numpy()
        parts.append(paired[valid])
    return pd.concat(parts, ignore_index=True)


def export_tree(model, classifier=False) -> dict:
    tree = model.tree_
    values = tree.value[:, 0, :]
    if classifier:
        positive = list(model.classes_).index(1) if 1 in model.classes_ else None
        value = np.zeros(len(values)) if positive is None else values[:, positive] / values.sum(axis=1)
    else: value = values[:, 0]
    return {"left": tree.children_left.tolist(), "right": tree.children_right.tolist(),
            "feature": tree.feature.tolist(), "threshold": tree.threshold.tolist(), "value": value.tolist()}


def positive_probability(model, x):
    return model.predict_proba(x)[:, list(model.classes_).index(1)] if 1 in model.classes_ else np.zeros(len(x))


def risk_metrics(y, probability, threshold) -> dict:
    bins = []
    for lower in np.arange(0, 1, .1):
        mask = (probability >= lower) & (probability < lower+.1 if lower < .9 else probability <= 1)
        if mask.any(): bins.append({"n": int(mask.sum()), "predicted": float(probability[mask].mean()), "observed": float(y[mask].mean())})
    return {"pr_auc": float(average_precision_score(y, probability)) if y.any() else None,
            "brier_score": float(brier_score_loss(y, probability)), "full_prevalence": float(y.mean()),
            "full_recall": float(recall_score(y, probability >= threshold, zero_division=0)),
            "ece": sum(b["n"] * abs(b["predicted"]-b["observed"]) for b in bins) / len(y), "reliability_bins": bins}


def train() -> dict:
    frame = build_observations()
    times = frame.observed_at.drop_duplicates().sort_values()
    train_end, calibration_end, validation_end = [times.iloc[int(len(times)*fraction)] for fraction in (.6, .7, .8)]
    artifact = {"version": datetime.now(timezone.utc).isoformat(), "region": "Taichung", "space_type": "general",
                "evaluation_end": frame.observed_at.max().isoformat(), "horizons": {}}
    report = {"observations": len(frame), "entities": int(frame.entity_key.nunique()),
              "first_observed_at": frame.observed_at.min().isoformat(), "last_observed_at": frame.observed_at.max().isoformat(),
              "split": "60% train / 10% calibrate / 10% select threshold and model / 20% test; purge labels crossing boundaries",
              "train_end": train_end.isoformat(), "calibration_end": calibration_end.isoformat(), "validation_end": validation_end.isoformat(),
              "label_policy": "first valid observation in [arrival, arrival+10min]; exclude faulty sensors and changed capacity",
              "production_go": False, "limitations": ["Less than eight continuous weeks", "Source update time unavailable", "Observed availability is not actual driver parking success"], "horizons": {}}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for horizon in (30, 60):
        paired = pair_targets(frame, horizon)
        train = paired[(paired.observed_at <= train_end) & (paired.target_at <= train_end)]
        calibration = paired[(paired.observed_at > train_end) & (paired.observed_at <= calibration_end) & (paired.target_at <= calibration_end)]
        validation = paired[(paired.observed_at > calibration_end) & (paired.observed_at <= validation_end) & (paired.target_at <= validation_end)]
        test = paired[paired.observed_at > validation_end]
        def x(part):
            return np.asarray([features(a, t, dt.to_pydatetime(), horizon) for a,t,dt in zip(part.available, part.total, part.observed_at)], dtype=np.float32)
        xt, xc, xv, xe = [x(part) for part in (train, calibration, validation, test)]
        print(f"train horizon={horizon}, rows={len(train)}, test={len(test)}", flush=True)
        choices = []
        for depth in (4, 8):
            model = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=100, random_state=42).fit(xt, train.target)
            choices.append((mean_absolute_error(validation.target, model.predict(xv)), model))
        best_mae, regression = min(choices, key=lambda item: item[0])
        kind = "persistence" if mean_absolute_error(validation.target, validation.available) <= best_mae else "decision_tree"
        risk = DecisionTreeClassifier(max_depth=8, min_samples_leaf=100, random_state=42).fit(xt, (train.target == 0).astype(int))
        calibrator = IsotonicRegression(out_of_bounds="clip").fit(positive_probability(risk, xc), (calibration.target == 0).astype(int))
        pv = calibrator.predict(positive_probability(risk, xv)); yv = (validation.target == 0).to_numpy()
        feasible = [float(t) for t in np.unique(pv) if recall_score(yv, pv >= t, zero_division=0) >= .8]
        threshold = max(feasible) if feasible else 0.0
        predicted = test.available.to_numpy() if kind == "persistence" else regression.predict(xe)
        probability = calibrator.predict(positive_probability(risk, xe)); y = (test.target == 0).to_numpy()
        metrics = {"mae": float(mean_absolute_error(test.target, predicted)), "rmse": float(np.sqrt(mean_squared_error(test.target, predicted))),
                   "persistence_mae": float(mean_absolute_error(test.target, test.available)), **risk_metrics(y, probability, threshold)}
        model = {"regression_kind": kind, "regression": export_tree(regression), "risk": export_tree(risk, True),
                 "calibration": {"x": calibrator.X_thresholds_.tolist(), "y": calibrator.y_thresholds_.tolist()},
                 "risk_threshold": threshold, "test_metrics": metrics}
        artifact["horizons"][str(horizon)] = model
        report["horizons"][str(horizon)] = {"train_rows": len(train), "calibration_rows": len(calibration), "validation_rows": len(validation), "test_rows": len(test),
            "purged_rows": len(paired)-sum(map(len, (train, calibration, validation, test))), "selected_regression": kind,
            "validation_mae": {"tree": float(best_mae), "persistence": float(mean_absolute_error(validation.target, validation.available))},
            "threshold": threshold, "threshold_validation_recall": float(recall_score(yv, pv >= threshold, zero_division=0)), "test_metrics": metrics}
        test = test.assign(predicted=predicted, full_probability=probability)
        test.to_parquet(DATA / f"heldout_predictions_{horizon}.parquet", index=False)
    (OUTPUT / "portable_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "training_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return report


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    train()
