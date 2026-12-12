"""Phase 2: build and evaluate the New Taipei parking forecasting dataset.

Raw JSONL is read-only.  The pipeline aggregates the last valid observation in
each 30-minute local-time bucket and uses DuckDB for out-of-core feature work.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import sqlite3
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/historical/new_taipei_roadside/extracted"
PHASE2 = ROOT / "data/historical/new_taipei_roadside/processed/phase2"
OBSERVATIONS = PHASE2 / "observations"
FEATURES = PHASE2 / "features"
MODELS = ROOT / "models/new_taipei/phase2"
TAIPEI = timezone(timedelta(hours=8))
DISTRICT_RE = re.compile(r"新北市([^縣市]+?[區鄉鎮市])")

OBS_SCHEMA = pa.schema([
    ("entity_key", pa.string()), ("segment_id_raw", pa.string()),
    ("segment_id_normalized", pa.string()), ("segment_name_raw", pa.string()),
    ("segment_name_normalized", pa.string()), ("district", pa.string()),
    ("bucket_time", pa.timestamp("us")), ("observed_at", pa.timestamp("us", tz="UTC")),
    ("available_spaces", pa.int32()), ("total_spaces", pa.int32()),
    ("source_file", pa.string()), ("valid_observation", pa.bool_()),
    ("missing_availabilities", pa.bool_()), ("name_encoding_issue", pa.bool_()),
])


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized_identity(segment_id: object, name: object) -> tuple[str, str, str, str, str, str]:
    raw_id = "" if segment_id is None else str(segment_id)
    if isinstance(name, dict):
        raw_name = str(name.get("Zh_tw") or name.get("En") or "")
    else:
        raw_name = "" if name is None else str(name)
    clean_id = unicodedata.normalize("NFC", raw_id).strip()
    clean_name = unicodedata.normalize("NFC", raw_name).strip()
    # Composite identity is conservative: uncertain ID/name pairs are never merged.
    canonical = json.dumps({"id": clean_id or None, "name": clean_name}, ensure_ascii=False,
                           sort_keys=True, separators=(",", ":"))
    entity_key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    match = DISTRICT_RE.search(clean_name)
    district = match.group(1) if match else "UNKNOWN"
    return entity_key, raw_id, clean_id, raw_name, clean_name, district


def source_files(limit_files: int | None = None) -> list[Path]:
    files = sorted(path for path in SOURCE.glob("*/*") if path.is_file() and path.suffix.lower() == ".jsonl")
    return files[:limit_files] if limit_files else files


def build_observations(output: Path = OBSERVATIONS, limit_files: int | None = None,
                       reset: bool = False) -> dict:
    if reset and output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)
    mapping_db = output.parent / "identity_mapping.sqlite3"
    if reset and mapping_db.exists():
        mapping_db.unlink()
    con = sqlite3.connect(mapping_db)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("""CREATE TABLE IF NOT EXISTS identity_variants (
        entity_key TEXT, segment_id_raw TEXT, segment_id_normalized TEXT,
        segment_name_raw TEXT, segment_name_normalized TEXT, district TEXT,
        first_seen TEXT, last_seen TEXT, observations INTEGER,
        PRIMARY KEY(entity_key, segment_id_raw, segment_name_raw))""")
    counters = defaultdict(int)
    started = time.perf_counter()
    files = source_files(limit_files)
    for index, path in enumerate(files, 1):
        marker = output / ".complete" / f"{path.parent.name}_{path.stem}.json"
        if marker.exists():
            counters["files_skipped"] += 1
            continue
        buckets: dict[tuple[str, datetime], dict] = {}
        identities: dict[tuple[str, str, str], list] = {}
        # utf-8-sig strips the optional BOM present in the first line of older files.
        with path.open("r", encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                counters["input_rows"] += 1
                try:
                    row = json.loads(line)
                    observed_utc = datetime.fromisoformat(row["DataCollectTime"].replace("Z", "+00:00"))
                    if observed_utc.tzinfo is None:
                        counters["invalid_timestamp"] += 1
                        continue
                    available = int(row["AvailableSpaces"])
                    total = int(row["TotalSpaces"])
                    if available < 0 or total <= 0 or available > total:
                        counters["invalid_capacity"] += 1
                        continue
                    identity = normalized_identity(row.get("ParkingSegmentID"), row.get("ParkingSegmentName"))
                except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                    counters["invalid_rows"] += 1
                    continue
                entity_key, raw_id, clean_id, raw_name, clean_name, district = identity
                local = observed_utc.astimezone(TAIPEI)
                bucket = local.replace(minute=(local.minute // 30) * 30, second=0, microsecond=0, tzinfo=None)
                key = (entity_key, bucket)
                candidate = {
                    "entity_key": entity_key, "segment_id_raw": raw_id,
                    "segment_id_normalized": clean_id, "segment_name_raw": raw_name,
                    "segment_name_normalized": clean_name, "district": district,
                    "bucket_time": bucket, "observed_at": observed_utc.astimezone(timezone.utc),
                    "available_spaces": available, "total_spaces": total,
                    "source_file": str(path.relative_to(ROOT)),
                    "valid_observation": True,
                    "missing_availabilities": "Availabilities" not in row,
                    "name_encoding_issue": "\ufffd" in raw_name,
                }
                previous = buckets.get(key)
                if previous is None or candidate["observed_at"] > previous["observed_at"]:
                    buckets[key] = candidate
                variant_key = (entity_key, raw_id, raw_name)
                stats = identities.setdefault(variant_key, [clean_id, clean_name, district,
                                                              observed_utc.isoformat(), observed_utc.isoformat(), 0])
                stats[3] = min(stats[3], observed_utc.isoformat())
                stats[4] = max(stats[4], observed_utc.isoformat())
                stats[5] += 1
        by_month: dict[str, list[dict]] = defaultdict(list)
        for row in buckets.values():
            by_month[row["bucket_time"].strftime("%Y%m")].append(row)
        written = 0
        for month, rows in by_month.items():
            partition = output / f"month={month}"
            partition.mkdir(parents=True, exist_ok=True)
            target = partition / f"{path.parent.name}_{path.stem}.parquet"
            temporary = target.with_suffix(".parquet.partial")
            table = pa.Table.from_pylist(rows, schema=OBS_SCHEMA)
            pq.write_table(table, temporary, compression="zstd", use_dictionary=True)
            temporary.replace(target)
            written += len(rows)
        con.executemany("""INSERT INTO identity_variants VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(entity_key, segment_id_raw, segment_name_raw) DO UPDATE SET
            first_seen=min(first_seen, excluded.first_seen),
            last_seen=max(last_seen, excluded.last_seen),
            observations=observations+excluded.observations""",
            [(key[0], key[1], values[0], key[2], values[1], values[2],
              values[3], values[4], values[5]) for key, values in identities.items()])
        con.commit()
        atomic_json(marker, {"source": str(path.relative_to(ROOT)), "input_rows": sum(v[5] for v in identities.values()),
                             "output_rows": written})
        counters["files_processed"] += 1
        counters["observation_rows"] += written
        print(f"[{index}/{len(files)}] {path.name}: {written:,} buckets", flush=True)
    export_identity_mapping(con, output.parent)
    con.close()
    counters["elapsed_seconds"] = round(time.perf_counter() - started, 3)
    counters["source_files"] = len(files)
    report = dict(counters)
    atomic_json(output.parent / "build_report.json", report)
    return report


def export_identity_mapping(con: sqlite3.Connection, output: Path) -> None:
    rows = con.execute("SELECT * FROM identity_variants ORDER BY entity_key, segment_id_raw, segment_name_raw").fetchall()
    columns = [item[0] for item in con.execute("SELECT * FROM identity_variants LIMIT 0").description]
    pq.write_table(pa.Table.from_pylist([dict(zip(columns, row)) for row in rows]),
                   output / "identity_mapping.parquet", compression="zstd")
    by_id: dict[str, list[tuple]] = defaultdict(list)
    for row in rows:
        if row[2]:
            by_id[row[2]].append(row)
    clean_by_id = {
        segment_id: {row[0]: row for row in variants if "\ufffd" not in row[4]}
        for segment_id, variants in by_id.items()
    }
    resolution = []
    for row in rows:
        source_key, _, clean_id, _, clean_name, district = row[:6]
        if "\ufffd" not in clean_name:
            canonical, resolved, status = source_key, clean_name, "exact_source_identity"
        else:
            candidates = clean_by_id.get(clean_id, {}) if clean_id else {}
            if len(candidates) == 1:
                candidate = next(iter(candidates.values()))
                canonical, resolved, district, status = (candidate[0], candidate[4], candidate[5],
                                                         "repaired_unique_id_evidence")
            else:
                canonical, resolved, status = source_key, clean_name, "unresolved_encoding_ambiguity"
        resolution.append({"source_entity_key": source_key, "canonical_entity_key": canonical,
                           "source_name": clean_name, "resolved_name": resolved,
                           "segment_id_normalized": clean_id, "district": district,
                           "resolution_status": status})
    resolution_rows = list({(item["source_entity_key"], item["canonical_entity_key"]): item
                            for item in resolution}.values())
    pq.write_table(pa.Table.from_pylist(resolution_rows), output / "identity_resolution.parquet", compression="zstd")
    id_names: dict[str, set[str]] = defaultdict(set)
    name_ids: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if row[2]: id_names[row[2]].add(row[4])
        if row[4] and row[2]: name_ids[row[4]].add(row[2])
    summary = {
        "identity_rule": "SHA-256 of normalized exact (trimmed ID or null, NFC-trimmed name); first 24 hex chars",
        "reason": "conservative composite key prevents unsupported merges of many-to-many source identifiers",
        "entities": len({row[0] for row in rows}), "raw_variants": len(rows),
        "blank_id_variants": sum(not row[2] for row in rows),
        "ids_with_multiple_names": sum(len(names) > 1 for names in id_names.values()),
        "names_with_multiple_ids": sum(len(ids) > 1 for ids in name_ids.values()),
        "unknown_district_variants": sum(row[5] == "UNKNOWN" for row in rows),
        "encoding_issue_variants": sum("\ufffd" in row[4] for row in rows),
        "encoding_repaired_with_unique_id_evidence": sum(item["resolution_status"] == "repaired_unique_id_evidence"
                                                          for item in resolution_rows),
        "encoding_unresolved": sum(item["resolution_status"] == "unresolved_encoding_ambiguity"
                                   for item in resolution_rows),
        "raw_values_modified": False,
    }
    atomic_json(output / "identity_report.json", summary)


def build_features(observations: Path = OBSERVATIONS, features: Path = FEATURES,
                   database: Path | None = None) -> dict:
    features.mkdir(parents=True, exist_ok=True)
    db = database or (PHASE2 / "phase2.duckdb")
    con = duckdb.connect(str(db))
    spill = PHASE2 / "duckdb_tmp"
    spill.mkdir(parents=True, exist_ok=True)
    con.execute("PRAGMA threads=2")
    con.execute("PRAGMA memory_limit='6GB'")
    con.execute("SET preserve_insertion_order=false")
    spill_path = str(spill).replace("\\", "/")
    con.execute(f"SET temp_directory='{spill_path}'")
    pattern = str(observations / "month=*/*.parquet").replace("\\", "/")
    resolution_path = str(observations.parent / "identity_resolution.parquet").replace("\\", "/")
    resolved_path_obj = features / "resolved_observations.parquet"
    if resolved_path_obj.exists():
        resolved_path_obj.unlink()
    resolved_path = str(resolved_path_obj).replace("\\", "/")
    regularized_path_obj = features / "regularized.parquet"
    if regularized_path_obj.exists():
        regularized_path_obj.unlink()
    regularized = str(regularized_path_obj).replace("\\", "/")
    output_dir = features / "supervised"
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)
    started = time.perf_counter()
    con.execute(f"""
    COPY (
      WITH joined AS (
        SELECT r.canonical_entity_key AS entity_key, r.resolved_name,
               CASE WHEN r.district = 'UNKNOWN' THEN o.district ELSE r.district END AS district,
               o.bucket_time, o.observed_at, o.available_spaces, o.total_spaces,
               row_number() OVER (PARTITION BY r.canonical_entity_key, o.bucket_time
                                  ORDER BY o.observed_at DESC) AS precedence
        FROM read_parquet('{pattern}', hive_partitioning=true) o
        JOIN read_parquet('{resolution_path}') r ON o.entity_key = r.source_entity_key
      ) SELECT entity_key, resolved_name, district, bucket_time, observed_at,
               available_spaces, total_spaces
        FROM joined WHERE precedence = 1
    ) TO '{resolved_path}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
    """)
    con.execute(f"""
    COPY (
      WITH observed AS (
        SELECT * FROM read_parquet('{resolved_path}')
      ), bounds AS (
        SELECT entity_key, any_value(resolved_name) AS resolved_name,
               any_value(district) AS district, min(bucket_time) AS first_time,
               max(bucket_time) AS last_time FROM observed GROUP BY entity_key
      ), grid AS (
        SELECT b.entity_key, b.resolved_name, b.district, t.bucket_time
        FROM bounds b, generate_series(b.first_time, b.last_time, INTERVAL 30 MINUTE) t(bucket_time)
      )
      SELECT g.*, o.observed_at, o.available_spaces, o.total_spaces,
             (o.available_spaces IS NOT NULL) AS valid_observation,
             (o.available_spaces IS NULL) AS missing_observation
      FROM grid g LEFT JOIN observed o USING(entity_key, bucket_time)
    ) TO '{regularized}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
    """)
    for bucket in range(16):
      output = str(output_dir / f"part-{bucket:02d}.parquet").replace("\\", "/")
      sql = f"""
      COPY (
      WITH resolved AS (
        SELECT *, 1 AS precedence FROM read_parquet('{resolved_path}')
        WHERE hash(entity_key) % 16 = {bucket}
      ), sequenced AS (
        SELECT *,
               lag(available_spaces, 1) OVER w AS lag_value_1,
               lag(bucket_time, 1) OVER w AS lag_time_1,
               lag(available_spaces, 2) OVER w AS lag_value_2,
               lag(bucket_time, 2) OVER w AS lag_time_2,
               lag(available_spaces, 48) OVER w AS lag_value_48,
               lag(bucket_time, 48) OVER w AS lag_time_48,
               lag(available_spaces, 336) OVER w AS lag_value_336,
               lag(bucket_time, 336) OVER w AS lag_time_336,
               lead(available_spaces, 1) OVER w AS target_30,
               lead(bucket_time, 1) OVER w AS target_time_30,
               lead(available_spaces, 2) OVER w AS target_60,
               lead(bucket_time, 2) OVER w AS target_time_60
        FROM resolved WHERE precedence = 1
        WINDOW w AS (PARTITION BY entity_key ORDER BY bucket_time)
      ), base AS (
        SELECT *, extract(hour FROM bucket_time)::INTEGER * 2
                    + floor(extract(minute FROM bucket_time) / 30)::INTEGER AS slot,
               extract(isodow FROM bucket_time)::INTEGER AS weekday,
               extract(month FROM bucket_time)::INTEGER AS month_num,
               CASE WHEN lag_time_1 = bucket_time - INTERVAL 30 MINUTE THEN lag_value_1 END AS lag_30,
               CASE WHEN lag_time_2 = bucket_time - INTERVAL 60 MINUTE THEN lag_value_2 END AS lag_60,
               CASE WHEN lag_time_48 = bucket_time - INTERVAL 1 DAY THEN lag_value_48 END AS lag_1d,
               CASE WHEN lag_time_336 = bucket_time - INTERVAL 7 DAY THEN lag_value_336 END AS lag_7d
        FROM sequenced
      ), history AS (
        SELECT *,
          avg(available_spaces) OVER hs AS historical_mean,
          median(available_spaces) OVER hs AS historical_median,
          avg(available_spaces) OVER recent AS rolling_1d_mean
        FROM base
        WINDOW hs AS (PARTITION BY entity_key, weekday, slot ORDER BY bucket_time
                      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING),
               recent AS (PARTITION BY entity_key ORDER BY bucket_time
                          RANGE BETWEEN INTERVAL 1 DAY PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING)
      ), long AS (
        SELECT *, 30 AS horizon_minutes, target_30 AS target_available,
               target_time_30 AS target_time FROM history
        UNION ALL
        SELECT *, 60 AS horizon_minutes, target_60 AS target_available,
               target_time_60 AS target_time FROM history
      )
      SELECT entity_key, district, bucket_time, target_time, horizon_minutes,
             available_spaces, total_spaces, lag_30, lag_60, lag_1d, lag_7d,
             historical_mean, historical_median, rolling_1d_mean,
             slot, weekday, month_num, (weekday >= 6)::INTEGER AS weekend,
             sin(2*pi()*slot/48) AS slot_sin, cos(2*pi()*slot/48) AS slot_cos,
             sin(2*pi()*weekday/7) AS weekday_sin, cos(2*pi()*weekday/7) AS weekday_cos,
             sin(2*pi()*month_num/12) AS month_sin, cos(2*pi()*month_num/12) AS month_cos,
             target_available
      FROM long
      WHERE available_spaces IS NOT NULL AND target_available IS NOT NULL
        AND target_time = bucket_time + horizon_minutes * INTERVAL 1 MINUTE
      ) TO '{output}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
      """
      con.execute(sql)
    regularized_stats = con.execute(f"""SELECT count(*) AS row_count,
        sum(valid_observation)::BIGINT AS valid_rows, sum(missing_observation)::BIGINT AS missing_rows
        FROM read_parquet('{regularized}')""").fetchone()
    output_pattern = str(output_dir / "*.parquet").replace("\\", "/")
    stats = con.execute(f"""SELECT count(*) AS row_count, min(bucket_time) first_time,
        max(target_time) last_target, count(DISTINCT entity_key) entities,
        sum(lag_30 IS NULL)::BIGINT missing_lag_30,
        sum(historical_median IS NULL)::BIGINT missing_historical
        FROM read_parquet('{output_pattern}')""").fetchone()
    report = dict(zip(["rows", "first_time", "last_target", "entities", "missing_lag_30",
                       "missing_historical"], stats))
    report = {key: (value.isoformat() if isinstance(value, datetime) else value) for key, value in report.items()}
    report["regularized_rows"] = regularized_stats[0]
    report["valid_observation_rows"] = regularized_stats[1]
    report["missing_observation_rows"] = regularized_stats[2]
    report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
    atomic_json(features.parent / "feature_report.json", report)
    con.close()
    return report


FEATURE_COLUMNS = ["available_spaces", "total_spaces", "lag_30", "lag_60", "lag_1d", "lag_7d",
                   "historical_mean", "historical_median", "rolling_1d_mean", "slot_sin", "slot_cos",
                   "weekday_sin", "weekday_cos", "month_sin", "month_cos", "weekend", "horizon_minutes"]


def train_and_evaluate(features: Path = FEATURES / "supervised", output: Path = MODELS) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    source_path = features / "*.parquet" if features.is_dir() else features
    source = str(source_path).replace("\\", "/")
    train_end, validation_end = con.execute(f"""SELECT quantile_disc(bucket_time, 0.6),
        quantile_disc(bucket_time, 0.8) FROM
        (SELECT DISTINCT bucket_time FROM read_parquet('{source}'))""").fetchone()
    first_time, last_time, total_rows = con.execute(f"""SELECT min(bucket_time), max(bucket_time), count(*)
        FROM read_parquet('{source}')""").fetchone()
    columns = ",".join(FEATURE_COLUMNS + ["target_available", "bucket_time", "district", "entity_key", "weekday", "slot"])
    split_counts = con.execute(f"""SELECT
      sum(bucket_time <= ? AND target_time <= ?)::BIGINT, sum(bucket_time > ? AND bucket_time <= ? AND target_time <= ?)::BIGINT,
      sum(bucket_time > ?)::BIGINT FROM read_parquet('{source}')""",
      [train_end, train_end, train_end, validation_end, validation_end, validation_end]).fetchone()
    fit_times, inference_times, metrics = {}, {}, []
    registry = {"created_by": "tools/phase2_pipeline.py", "trusted_local_artifacts": {}}
    for horizon in (30, 60):
        train = con.execute(f"SELECT {columns} FROM read_parquet('{source}') WHERE horizon_minutes=? AND bucket_time <= ? AND target_time <= ?",
                            [horizon, train_end, train_end]).fetch_df()
        test = con.execute(f"SELECT {columns} FROM read_parquet('{source}') WHERE horizon_minutes=? AND bucket_time > ?",
                           [horizon, validation_end]).fetch_df()
        baseline_mean = test["historical_mean"].fillna(test["available_spaces"]).to_numpy()
        baseline_median = test["historical_median"].fillna(test["available_spaces"]).to_numpy()
        medians = train[FEATURE_COLUMNS].median(numeric_only=True).fillna(0).to_dict()
        for frame in (train, test):
            frame[FEATURE_COLUMNS] = frame[FEATURE_COLUMNS].fillna(medians).astype("float32")
            frame["target_available"] = frame["target_available"].astype("float32")
        models = {
            "random_forest": RandomForestRegressor(n_estimators=8, max_depth=14, min_samples_leaf=20,
                max_features=0.8, max_samples=None, n_jobs=-1, random_state=42),
            "hist_gradient_boosting": HistGradientBoostingRegressor(max_iter=250, learning_rate=0.08,
                max_leaf_nodes=31, l2_regularization=1.0, random_state=42),
        }
        predictions: dict[str, np.ndarray] = {
            "persistence": test["available_spaces"].to_numpy(),
            "historical_mean": baseline_mean,
            "historical_median": baseline_median,
        }
        for name, model in models.items():
            key = f"{name}_{horizon}"
            started = time.perf_counter(); model.fit(train[FEATURE_COLUMNS], train["target_available"]); fit_times[key] = time.perf_counter() - started
            started = time.perf_counter(); predictions[name] = model.predict(test[FEATURE_COLUMNS]); inference_times[key] = time.perf_counter() - started
            model_path = output / f"{key}.joblib"
            joblib.dump({"model": model, "features": FEATURE_COLUMNS, "fill_values": medians,
                         "horizon_minutes": horizon, "trained_by": "tools/phase2_pipeline.py",
                         "trusted_local_artifact": True}, model_path)
            registry["trusted_local_artifacts"][model_path.name] = sha256_file(model_path)
        y = test["target_available"].to_numpy()
        for name, predicted in predictions.items():
            predicted = np.clip(predicted, 0, test["total_spaces"].to_numpy())
            dimensions = {
                "horizon": np.full(len(test), str(horizon)), "district": test["district"].to_numpy(),
                "entity": test["entity_key"].to_numpy(),
                "day_type": np.where(test["weekday"] >= 6, "weekend", "weekday"),
                "peak": np.where(test["slot"].isin([14,15,16,17,34,35,36,37]), "peak", "off_peak"),
            }
            for dimension, series in dimensions.items():
                errors = y - predicted
                grouped = pd.DataFrame({"group": series, "absolute": np.abs(errors),
                                        "squared": np.square(errors)}).groupby("group", sort=False).agg(
                    n=("absolute", "size"), absolute_error_sum=("absolute", "sum"),
                    squared_error_sum=("squared", "sum"))
                for group, values in grouped.iterrows():
                    count = int(values["n"]); absolute = float(values["absolute_error_sum"]); squared = float(values["squared_error_sum"])
                    metrics.append({"model": name, "scope": dimension, "group": str(group), "n": count,
                                    "absolute_error_sum": absolute, "squared_error_sum": squared,
                                    "mae": absolute / count, "rmse": math.sqrt(squared / count),
                                    "inference_seconds": inference_times.get(f"{name}_{horizon}")})
        del train, test
    atomic_json(output / "model_registry.json", registry)
    con.close()
    horizon_metrics = [item for item in metrics if item["scope"] == "horizon"]
    for name in sorted({item["model"] for item in horizon_metrics}):
        selected = [item for item in horizon_metrics if item["model"] == name]
        count = sum(item["n"] for item in selected)
        absolute = sum(item["absolute_error_sum"] for item in selected)
        squared = sum(item["squared_error_sum"] for item in selected)
        metrics.append({"model": name, "scope": "overall", "group": "all", "n": count,
                        "absolute_error_sum": absolute, "squared_error_sum": squared,
                        "mae": absolute / count, "rmse": math.sqrt(squared / count),
                        "inference_seconds": sum(item["inference_seconds"] or 0 for item in selected)})
    metrics_frame = pd.DataFrame(metrics)
    metrics_frame.to_csv(PHASE2 / "model_metrics.csv", index=False, encoding="utf-8-sig")
    overall = metrics_frame[metrics_frame.scope == "overall"].sort_values("mae")
    report = {
        "data_scope": {"rows": int(total_rows), "first_time": first_time.isoformat(), "last_time": last_time.isoformat(),
                       "train_end": train_end.isoformat(), "validation_end": validation_end.isoformat(),
                       "train_rows": int(split_counts[0]), "validation_rows": int(split_counts[1]),
                       "test_rows": int(split_counts[2])},
        "features": FEATURE_COLUMNS, "target": "remaining available spaces at exact +30/+60 minutes",
        "split": "global chronological 60/20/20 with cross-boundary target labels purged; all models share the same test rows",
        "fit_seconds": fit_times, "random_forest_sampling": "standard full-size bootstrap per tree from the complete training split",
        "overall_metrics": overall.to_dict(orient="records"),
        "best_model_by_mae": overall.iloc[0]["model"],
    }
    atomic_json(PHASE2 / "training_report.json", report)
    return report


def benchmark_baselines(features: Path = FEATURES / "supervised") -> dict:
    """Measure vectorized baseline inference only, excluding Parquet I/O."""
    report_path = PHASE2 / "training_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    validation_end = datetime.fromisoformat(report["data_scope"]["validation_end"])
    source_path = features / "*.parquet" if features.is_dir() else features
    source = str(source_path).replace("\\", "/")
    con = duckdb.connect()
    measured: dict[str, float] = defaultdict(float)
    by_horizon: dict[tuple[str, str], float] = {}
    for horizon in (30, 60):
        frame = con.execute(f"""SELECT available_spaces, historical_mean, historical_median
            FROM read_parquet('{source}') WHERE horizon_minutes=? AND bucket_time > ?""",
            [horizon, validation_end]).fetch_df()
        operations = {
            "persistence": lambda: frame["available_spaces"].to_numpy(copy=True),
            "historical_mean": lambda: frame["historical_mean"].fillna(frame["available_spaces"]).to_numpy(),
            "historical_median": lambda: frame["historical_median"].fillna(frame["available_spaces"]).to_numpy(),
        }
        for name, operation in operations.items():
            samples = []
            for _ in range(5):
                started = time.perf_counter(); operation(); samples.append(time.perf_counter() - started)
            elapsed = float(np.median(samples))
            by_horizon[(name, str(horizon))] = elapsed
            measured[name] += elapsed
    con.close()
    metrics_path = PHASE2 / "model_metrics.csv"
    metrics = pd.read_csv(metrics_path)
    for (name, horizon), elapsed in by_horizon.items():
        metrics.loc[(metrics.model == name) & (metrics.scope == "horizon") &
                    (metrics.group.astype(str) == horizon), "inference_seconds"] = elapsed
    for name, elapsed in measured.items():
        metrics.loc[(metrics.model == name) & (metrics.scope == "overall"), "inference_seconds"] = elapsed
    metrics.to_csv(metrics_path, index=False, encoding="utf-8-sig")
    report["baseline_inference_seconds"] = dict(measured)
    for row in report["overall_metrics"]:
        if row["model"] in measured:
            row["inference_seconds"] = measured[row["model"]]
    atomic_json(report_path, report)
    return dict(measured)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build"); build.add_argument("--limit-files", type=int); build.add_argument("--reset", action="store_true")
    sub.add_parser("features")
    sub.add_parser("train")
    sub.add_parser("benchmark-baselines")
    all_parser = sub.add_parser("all"); all_parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    if args.command in {"build", "all"}:
        print(json.dumps(build_observations(limit_files=getattr(args, "limit_files", None),
                                            reset=getattr(args, "reset", False)), ensure_ascii=False, indent=2))
    if args.command in {"features", "all"}:
        print(json.dumps(build_features(), ensure_ascii=False, indent=2))
    if args.command in {"train", "all"}:
        print(json.dumps(train_and_evaluate(), ensure_ascii=False, indent=2))
    if args.command == "benchmark-baselines":
        print(json.dumps(benchmark_baselines(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
