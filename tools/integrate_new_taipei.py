"""Safe, resumable integration and quality audit for New Taipei parking data."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DATA = ROOT / "新北市路邊停車路段剩餘位歷史資料"
SOURCE_MODEL = ROOT / "新北停車完整模型"
DATA_ROOT = ROOT / "data/historical/new_taipei_roadside"
RAW = DATA_ROOT / "raw"
EXTRACTED = DATA_ROOT / "extracted"
PROCESSED = DATA_ROOT / "processed"
MODEL_DIR = ROOT / "models/new_taipei"
NOTEBOOK_DIR = ROOT / "notebooks/new_taipei"
MANIFEST = PROCESSED / "integration_manifest.json"
QUALITY = PROCESSED / "data_quality_report.json"
MODEL_REPORT = PROCESSED / "model_compatibility_report.json"
EXPECTED_MONTHS = [f"{year}{month:02d}" for year, start, end in ((2025, 5, 12), (2026, 1, 11)) for month in range(start, end + 1)]


def sha256(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"version": 1, "archives": {}, "copies": {}, "updated_at": None}


def source_inventory() -> dict:
    archives = {}
    for path in sorted(SOURCE_DATA.glob("*.zip")):
        month = path.stem
        entry = {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": sha256(path)}
        try:
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                entry.update({"valid_zip": True, "entries": len(infos), "files": sum(not item.is_dir() for item in infos), "uncompressed_bytes": sum(item.file_size for item in infos)})
        except zipfile.BadZipFile as exc:
            entry.update({"valid_zip": False, "error": f"BadZipFile: {exc}"})
        archives[month] = entry
    return {
        "expected_months": EXPECTED_MONTHS,
        "found_months": sorted(archives),
        "missing_months": sorted(set(EXPECTED_MONTHS) - set(archives)),
        "archives": archives,
        "model": file_metadata(SOURCE_MODEL / "model.joblib"),
        "notebook": file_metadata(SOURCE_MODEL / "parking_interval_forecast.ipynb"),
    }


def file_metadata(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": sha256(path)} if path.exists() else {"path": str(path.relative_to(ROOT)), "missing": True}


def copy_verified(source: Path, destination: Path, manifest: dict) -> None:
    source_hash = sha256(source)
    if destination.exists() and destination.stat().st_size == source.stat().st_size and sha256(destination) == source_hash:
        status = "verified_existing"
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".partial")
        shutil.copy2(source, temporary)
        if sha256(temporary) != source_hash:
            raise IOError(f"copy checksum mismatch: {source}")
        os.replace(temporary, destination)
        status = "copied"
    manifest["copies"][str(destination.relative_to(ROOT))] = {"source": str(source.relative_to(ROOT)), "sha256": source_hash, "bytes": source.stat().st_size, "status": status}


def copy_sources(manifest: dict) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for source in sorted(SOURCE_DATA.glob("*.zip")):
        copy_verified(source, RAW / source.name, manifest)
        manifest["updated_at"] = datetime.now().astimezone().isoformat()
        atomic_json(MANIFEST, manifest)
    copy_verified(SOURCE_MODEL / "model.joblib", MODEL_DIR / "model.joblib", manifest)
    copy_verified(SOURCE_MODEL / "parking_interval_forecast.ipynb", NOTEBOOK_DIR / "parking_interval_forecast.ipynb", manifest)
    manifest["updated_at"] = datetime.now().astimezone().isoformat()
    atomic_json(MANIFEST, manifest)


def safe_member_name(member: zipfile.ZipInfo, month: str, used: set[str]) -> str:
    raw = member.filename.replace("\\", "/")
    pure = PurePosixPath(raw)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"Zip Slip path rejected: {raw!r}")
    date_match = re.search(r"(20\d{2}-\d{2}-\d{2})", raw)
    suffix = Path(pure.name).suffix.lower() or ".jsonl"
    base = date_match.group(1) if date_match else re.sub(r"[^A-Za-z0-9._-]+", "_", Path(pure.name).stem).strip("_") or "record"
    candidate = f"{base}{suffix}"
    if candidate.casefold() in used:
        candidate = f"{base}-{member.CRC:08x}{suffix}"
    used.add(candidate.casefold())
    return candidate


def extract_archive(path: Path, manifest: dict, retries: int = 2) -> None:
    month = path.stem
    record = manifest["archives"].setdefault(month, {})
    record.update({"archive": str(path.relative_to(ROOT)), "sha256": sha256(path), "status": "checking"})
    atomic_json(MANIFEST, manifest)
    if not zipfile.is_zipfile(path):
        record.update({"status": "invalid_zip", "error": "not a ZIP file"})
        atomic_json(MANIFEST, manifest)
        return
    target_dir = EXTRACTED / month
    target_dir.mkdir(parents=True, exist_ok=True)
    completed = record.setdefault("completed", {})
    with zipfile.ZipFile(path) as archive:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        used = set()
        planned = [(item, safe_member_name(item, month, used)) for item in infos]
        record.update({"entries": len(archive.infolist()), "files": len(planned), "uncompressed_bytes": sum(item.file_size for item, _ in planned), "status": "extracting"})
        atomic_json(MANIFEST, manifest)
        for item, name in planned:
            destination = target_dir / name
            key = item.filename
            prior = completed.get(key)
            if prior and destination.exists() and destination.stat().st_size == item.file_size and prior.get("crc32") == f"{item.CRC:08x}":
                continue
            last_error = None
            for attempt in range(retries + 1):
                try:
                    temporary = destination.with_suffix(destination.suffix + ".partial")
                    crc = 0
                    with archive.open(item) as source, temporary.open("wb") as output:
                        while True:
                            block = source.read(4 * 1024 * 1024)
                            if not block:
                                break
                            output.write(block)
                            import zlib
                            crc = zlib.crc32(block, crc)
                    if temporary.stat().st_size != item.file_size or (crc & 0xFFFFFFFF) != item.CRC:
                        raise IOError("size or CRC mismatch")
                    os.replace(temporary, destination)
                    completed[key] = {"target": str(destination.relative_to(ROOT)), "bytes": item.file_size, "crc32": f"{item.CRC:08x}", "attempts": attempt + 1}
                    record["completed_files"] = len(completed)
                    atomic_json(MANIFEST, manifest)
                    last_error = None
                    break
                except (OSError, EOFError, zipfile.BadZipFile) as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    time.sleep(min(2 ** attempt, 5))
            if last_error:
                record.setdefault("failures", {})[key] = last_error
                record["status"] = "partial_failure"
                atomic_json(MANIFEST, manifest)
        if not record.get("failures") and len(completed) == len(planned):
            record["status"] = "complete"
        atomic_json(MANIFEST, manifest)


def extract_all(manifest: dict) -> None:
    for archive in sorted(RAW.glob("*.zip")):
        extract_archive(archive, manifest)


def scalar_summary(value, field: str, stats: dict) -> None:
    if value is None or value == "":
        stats["missing_fields"][field] += 1
        return
    if isinstance(value, bool):
        stats["types"][field]["bool"] += 1
    elif isinstance(value, (int, float)):
        stats["types"][field][type(value).__name__] += 1
        current = stats["numeric"].setdefault(field, {"min": value, "max": value, "negative": 0})
        current["min"] = min(current["min"], value)
        current["max"] = max(current["max"], value)
        current["negative"] += int(value < 0)
    else:
        stats["types"][field][type(value).__name__] += 1


def analyze_jsonl() -> dict:
    stats = {"files": 0, "bytes": 0, "lines": 0, "valid_json": 0, "invalid_json": 0, "blank_lines": 0, "duplicate_records": 0, "schema_counts": Counter(), "missing_fields": Counter(), "types": defaultdict(Counter), "numeric": {}, "filename_date_min": None, "filename_date_max": None, "timestamp_min": None, "timestamp_max": None, "invalid_timestamps": 0, "files_detail": [], "segment_fields": Counter(), "segment_missing": 0, "available_gt_total": 0, "top_level_negative_capacity": 0, "nested_available_gt_spaces": 0, "nested_negative_capacity": 0}
    segment_names = defaultdict(set)
    name_segments = defaultdict(set)
    duplicate_db = PROCESSED / "record_fingerprints.sqlite3"
    if duplicate_db.exists():
        duplicate_db.unlink()
    connection = sqlite3.connect(duplicate_db)
    connection.execute("PRAGMA journal_mode=OFF")
    connection.execute("PRAGMA synchronous=OFF")
    connection.execute("PRAGMA locking_mode=EXCLUSIVE")
    connection.execute("CREATE TABLE fingerprints (value BLOB PRIMARY KEY) WITHOUT ROWID")
    fingerprint_batch = []

    def flush_fingerprints() -> None:
        if not fingerprint_batch:
            return
        before = connection.total_changes
        connection.executemany("INSERT OR IGNORE INTO fingerprints(value) VALUES (?)", ((value,) for value in fingerprint_batch))
        stats["duplicate_records"] += len(fingerprint_batch) - (connection.total_changes - before)
        fingerprint_batch.clear()
    date_pattern = re.compile(r"(20\d{2}-\d{2}-\d{2})")
    segment_candidates = ("id", "ID", "road_id", "segment_id", "Section_ID", "section_id", "ParkingSegmentID", "RoadSectionID")
    for path in sorted(EXTRACTED.rglob("*.jsonl")):
        detail = {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "lines": 0, "valid": 0, "invalid": 0}
        stats["files"] += 1
        stats["bytes"] += path.stat().st_size
        match = date_pattern.search(path.name)
        if match:
            date = match.group(1)
            stats["filename_date_min"] = min(stats["filename_date_min"] or date, date)
            stats["filename_date_max"] = max(stats["filename_date_max"] or date, date)
        with path.open("rb") as handle:
            for raw in handle:
                detail["lines"] += 1
                stats["lines"] += 1
                stripped = raw.strip()
                if not stripped:
                    stats["blank_lines"] += 1
                    continue
                fingerprint = hashlib.blake2b(stripped, digest_size=16).digest()
                fingerprint_batch.append(fingerprint)
                if len(fingerprint_batch) >= 50_000:
                    flush_fingerprints()
                try:
                    obj = json.loads(stripped)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    detail["invalid"] += 1
                    stats["invalid_json"] += 1
                    continue
                detail["valid"] += 1
                stats["valid_json"] += 1
                if not isinstance(obj, dict):
                    stats["schema_counts"][f"<{type(obj).__name__}>"] += 1
                    continue
                keys = tuple(sorted(obj))
                stats["schema_counts"]["|".join(keys)] += 1
                segment_found = False
                for key, value in obj.items():
                    scalar_summary(value, key, stats)
                    if key in segment_candidates:
                        stats["segment_fields"][key] += 1
                        segment_found = segment_found or value not in (None, "")
                if not segment_found:
                    stats["segment_missing"] += 1
                segment_id = obj.get("ParkingSegmentID")
                segment_name = obj.get("ParkingSegmentName")
                if segment_id not in (None, ""):
                    normalized_id = str(segment_id)
                    normalized_name = json.dumps(segment_name, ensure_ascii=False, sort_keys=True) if segment_name not in (None, "") else "<missing>"
                    segment_names[normalized_id].add(normalized_name)
                    name_segments[normalized_name].add(normalized_id)
                timestamp = obj.get("DataCollectTime")
                if timestamp:
                    try:
                        parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
                        normalized = parsed.isoformat()
                        stats["timestamp_min"] = min(stats["timestamp_min"] or normalized, normalized)
                        stats["timestamp_max"] = max(stats["timestamp_max"] or normalized, normalized)
                    except ValueError:
                        stats["invalid_timestamps"] += 1
                total = obj.get("TotalSpaces")
                available = obj.get("AvailableSpaces")
                if isinstance(total, (int, float)) and isinstance(available, (int, float)):
                    stats["available_gt_total"] += int(available > total)
                    stats["top_level_negative_capacity"] += int(total < 0 or available < 0)
                availabilities = obj.get("Availabilities")
                if isinstance(availabilities, list):
                    for detail_item in availabilities:
                        if not isinstance(detail_item, dict):
                            continue
                        number = detail_item.get("NumberOfSpaces")
                        nested_available = detail_item.get("AvailableSpaces")
                        if isinstance(number, (int, float)) and isinstance(nested_available, (int, float)):
                            stats["nested_available_gt_spaces"] += int(nested_available > number)
                            stats["nested_negative_capacity"] += int(number < 0 or nested_available < 0)
        flush_fingerprints()
        connection.commit()
        stats["files_detail"].append(detail)
    connection.close()
    schema_fields = [set(schema.split("|")) for schema in stats["schema_counts"] if not schema.startswith("<")]
    all_fields = set().union(*schema_fields) if schema_fields else set()
    structural_missing = Counter()
    for schema, count in stats["schema_counts"].items():
        if schema.startswith("<"):
            continue
        structural_missing.update({field: count for field in all_fields - set(schema.split("|"))})
    conflicting_ids = {key: sorted(value) for key, value in segment_names.items() if len(value) > 1}
    shared_names = {key: sorted(value) for key, value in name_segments.items() if key != "<missing>" and len(value) > 1}
    return {
        **{key: value for key, value in stats.items() if key not in {"schema_counts", "missing_fields", "types", "segment_fields"}},
        "schema_counts": dict(stats["schema_counts"].most_common()),
        "blank_or_null_fields": dict(stats["missing_fields"]),
        "structurally_missing_fields": dict(structural_missing),
        "types": {key: dict(value) for key, value in stats["types"].items()},
        "segment_fields": dict(stats["segment_fields"]),
        "unique_segment_ids": len(segment_names),
        "unique_segment_names": len(name_segments),
        "segment_ids_with_multiple_names": len(conflicting_ids),
        "segment_names_shared_by_multiple_ids": len(shared_names),
        "segment_id_conflict_examples": dict(list(conflicting_ids.items())[:20]),
        "shared_name_examples": dict(list(shared_names.items())[:20]),
    }


def write_derived_quality_outputs(report: dict) -> None:
    monthly = defaultdict(lambda: {"files": 0, "lines": 0, "bytes": 0, "dates": []})
    for item in report["files_detail"]:
        path = Path(item["path"])
        month = path.parts[-2]
        value = monthly[month]
        value["files"] += 1
        value["lines"] += item["lines"]
        value["bytes"] += item["bytes"]
        value["dates"].append(path.stem)
    for month, value in monthly.items():
        dates = sorted(value.pop("dates"))
        value["date_min"] = dates[0]
        value["date_max"] = dates[-1]
        start = datetime.strptime(month + "01", "%Y%m%d").date()
        if month == "202611":
            end = datetime.strptime("20261102", "%Y%m%d").date()
        else:
            next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
            end = next_month - timedelta(days=1)
        expected = []
        cursor = start
        while cursor <= end:
            expected.append(cursor.isoformat())
            cursor += timedelta(days=1)
        value["missing_dates_in_calendar_month"] = sorted(set(expected) - set(dates))
    atomic_json(PROCESSED / "monthly_coverage.json", dict(sorted(monthly.items())))
    dictionary = {}
    for field, observed_types in report["types"].items():
        dictionary[field] = {"observed_types": observed_types, "blank_or_null": report["blank_or_null_fields"].get(field, 0), "structurally_missing": report["structurally_missing_fields"].get(field, 0), "numeric_range": report["numeric"].get(field)}
    atomic_json(PROCESSED / "data_dictionary.json", dictionary)


def inspect_notebook_and_model() -> dict:
    notebook_path = NOTEBOOK_DIR / "parking_interval_forecast.ipynb"
    model_path = MODEL_DIR / "model.joblib"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    code_cells = ["".join(cell.get("source", [])) for cell in notebook.get("cells", []) if cell.get("cell_type") == "code"]
    syntax = []
    imports = Counter()
    for index, code in enumerate(code_cells):
        cleaned = "\n".join(line for line in code.splitlines() if not line.lstrip().startswith("%"))
        try:
            tree = ast.parse(cleaned)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports[node.module.split(".")[0]] += 1
        except SyntaxError as exc:
            syntax.append({"cell": index, "line": exc.lineno, "message": exc.msg})
    joined = "\n".join(code_cells)
    features = ["total", "sin(slot/48)", "cos(slot/48)", "sin(weekday/7)", "cos(weekday/7)", "sin(month/12)", "cos(month/12)", "weekend"] if "np.sin(2*np.pi*slot/48)" in joined else []
    static_pickle = {"compression": "unknown", "decompressed_bytes": None, "strings_before_numpy_payload": [], "parse_stopped": None}
    try:
        import pickletools
        import zlib
        payload = zlib.decompress(model_path.read_bytes())
        static_pickle["compression"] = "zlib"
        static_pickle["decompressed_bytes"] = len(payload)
        try:
            for operation, argument, _ in pickletools.genops(payload):
                if isinstance(argument, str) and argument not in static_pickle["strings_before_numpy_payload"]:
                    static_pickle["strings_before_numpy_payload"].append(argument)
        except ValueError as exc:
            static_pickle["parse_stopped"] = str(exc)
    except (OSError, zlib.error) as exc:
        static_pickle["parse_stopped"] = f"{type(exc).__name__}: {exc}"
    inferred_estimator = "HistGradientBoostingRegressor" if "HistGradientBoostingRegressor" in static_pickle["strings_before_numpy_payload"] else "unverified"
    inferred_feature_count = 8 if "n_features_in_" in static_pickle["strings_before_numpy_payload"] and features else None
    return {
        "model": {**file_metadata(model_path), "trusted": False, "deserialized": False, "reason": "joblib/pickle can execute code during load; source and training pipeline are not trusted", "magic_hex": model_path.read_bytes()[:16].hex(), "safe_static_inspection": static_pickle, "estimator_inferred": inferred_estimator, "feature_count_inferred_from_notebook": inferred_feature_count},
        "notebook": {**file_metadata(notebook_path), "nbformat": notebook.get("nbformat"), "code_cells": len(code_cells), "execution_counts": [cell.get("execution_count") for cell in notebook.get("cells", []) if cell.get("cell_type") == "code"], "imports": sorted(imports), "syntax_errors": syntax, "calls_joblib_load": "joblib.load" in joined, "features_inferred_from_code": features, "prediction_target_inferred": "availability ratio multiplied by latest_total", "training_period": "not stored in notebook; unverified", "package_versions": "not pinned; only package names appear in %pip install", "leakage_risks": ["latest_total provenance and cutoff are undocumented", "no training code or temporal split is included", "model may have been trained using future-period aggregates"]},
        "compatibility": {"status": "not_validated", "safe_inference_run": False, "reasons": ["untrusted joblib was not deserialized", "notebook has syntax/encoding corruption" if syntax else "notebook syntax parsed", "training schema and fitted estimator metadata unavailable without trusted serialization"]},
    }


def run_all() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    atomic_json(PROCESSED / "source_inventory.json", inventory)
    manifest = load_manifest()
    copy_sources(manifest)
    extract_all(manifest)
    quality = analyze_jsonl()
    atomic_json(QUALITY, quality)
    write_derived_quality_outputs(quality)
    model_report = inspect_notebook_and_model()
    atomic_json(MODEL_REPORT, model_report)
    print(json.dumps({"inventory": {"found": inventory["found_months"], "missing": inventory["missing_months"]}, "quality": {key: quality[key] for key in ("files", "lines", "valid_json", "invalid_json", "duplicate_records", "timestamp_min", "timestamp_max")}, "model": model_report["compatibility"]}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("inventory", "copy", "extract", "analyze", "model", "all"), default="all", nargs="?")
    args = parser.parse_args()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    if args.command == "inventory":
        report = source_inventory(); atomic_json(PROCESSED / "source_inventory.json", report); print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.command == "copy":
        manifest = load_manifest(); copy_sources(manifest)
    elif args.command == "extract":
        manifest = load_manifest(); extract_all(manifest)
    elif args.command == "analyze":
        report = analyze_jsonl(); atomic_json(QUALITY, report); write_derived_quality_outputs(report); print(json.dumps({key: report[key] for key in ("files", "lines", "valid_json", "invalid_json", "duplicate_records", "timestamp_min", "timestamp_max", "available_gt_total", "unique_segment_ids")}, ensure_ascii=False, indent=2))
    elif args.command == "model":
        report = inspect_notebook_and_model(); atomic_json(MODEL_REPORT, report); print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        run_all()


if __name__ == "__main__":
    main()
