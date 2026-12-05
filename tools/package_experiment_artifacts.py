"""Package and verify the four registered Phase 2 models without loading pickle."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
STEM = "ParkLens_Experiment_Artifacts_20261205"
PREFIX = "ParkLens_Experiment_Artifacts/"
RELEASE = ROOT / "final/deployment/release"
REGISTRY = "models/new_taipei/phase2/model_registry.json"
MODEL_NAMES = (
    "random_forest_30.joblib", "hist_gradient_boosting_30.joblib",
    "random_forest_60.joblib", "hist_gradient_boosting_60.joblib",
)
MODEL_PATHS = tuple("models/new_taipei/phase2/" + name for name in MODEL_NAMES)
FILES = (
    REGISTRY, *MODEL_PATHS,
    "data/historical/new_taipei_roadside/README.md",
    "data/historical/new_taipei_roadside/processed/source_inventory.json",
    "data/historical/new_taipei_roadside/processed/integration_manifest.json",
    "data/historical/new_taipei_roadside/processed/data_quality_report.json",
    "data/historical/new_taipei_roadside/processed/data_dictionary.json",
    "data/historical/new_taipei_roadside/processed/cleaning_decisions.json",
    "data/historical/new_taipei_roadside/processed/monthly_coverage.json",
    "data/historical/new_taipei_roadside/processed/model_compatibility_report.json",
    "data/historical/new_taipei_roadside/processed/phase2/build_report.json",
    "data/historical/new_taipei_roadside/processed/phase2/identity_report.json",
    "data/historical/new_taipei_roadside/processed/phase2/feature_report.json",
    "data/historical/new_taipei_roadside/processed/phase2/training_report.json",
    "data/historical/new_taipei_roadside/processed/phase2/model_metrics.csv",
    "data/historical/new_taipei_roadside/processed/phase2/phase2_5_audit.json",
    "final/evidence/new_taipei_metrics.csv",
    "final/evidence/new_taipei_stratified_metrics.csv",
    "final/evidence/summary.json", "final/evidence/provenance.json",
    "PHASE2_REPORT.md", "PHASE2_5_REPORT.md", "pyproject.toml", "predict.py",
    "tools/integrate_new_taipei.py", "tools/phase2_pipeline.py",
    "tools/package_experiment_artifacts.py", "final/EXPERIMENT_HANDOVER.md",
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_models(contents: dict[str, bytes]) -> dict[str, str]:
    registry = json.loads(contents[REGISTRY])["trusted_local_artifacts"]
    if set(registry) != set(MODEL_NAMES):
        raise ValueError("Registry must name exactly the four expected Phase 2 models")
    for name in MODEL_NAMES:
        if digest(contents["models/new_taipei/phase2/" + name]) != registry[name]:
            raise ValueError(f"Registry SHA-256 mismatch: {name}")
    return registry


def verify_archive(path: Path) -> dict:
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read(PREFIX + "MANIFEST.json"))
        expected = {PREFIX + item["path"] for item in manifest["files"]}
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != expected | {PREFIX + "MANIFEST.json"}:
            raise ValueError("ZIP members do not exactly match its manifest")
        if {item["path"] for item in manifest["files"]} != set(FILES):
            raise ValueError("ZIP contents differ from the explicit experiment allowlist")
        contents = {}
        for item in manifest["files"]:
            data = archive.read(PREFIX + item["path"])
            if len(data) != item["bytes"] or digest(data) != item["sha256"]:
                raise ValueError(f"ZIP content mismatch: {item['path']}")
            contents[item["path"]] = data
        models = check_models(contents)
    return {"verified_files": len(contents), "verified_models": len(models),
            "sha256": digest(path.read_bytes()), "bytes": path.stat().st_size,
            "model_deserialization_performed": False, "status": "passed"}


def build_archive() -> tuple[Path, dict]:
    # An explicit file list prevents large datasets or unrelated model files
    # from being added when directories gain new content.
    contents = {name: (ROOT / name).read_bytes() for name in FILES}
    models = check_models(contents)
    manifest = {
        "schema": "parklens-experiment-artifacts-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evidence_cutoff_taipei": "2026-12-05T13:21:00+08:00",
        "scope": "Existing offline results and registered weights; no full retraining dataset",
        "source_redistribution_rights": "not_verified; local handover only",
        "model_registry_sha256": digest(contents[REGISTRY]),
        "verified_model_hashes": models,
        "model_deserialization_performed": False,
        "files": [{"path": name, "bytes": len(data), "sha256": digest(data)}
                  for name, data in sorted(contents.items())],
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    RELEASE.mkdir(parents=True, exist_ok=True)
    destination = RELEASE / (STEM + ".zip")
    temporary = RELEASE / (STEM + ".zip.partial")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(contents.items()):
            archive.writestr(PREFIX + name, data)
        archive.writestr(PREFIX + "MANIFEST.json", manifest_bytes)
    result = verify_archive(temporary)
    temporary.replace(destination)
    (RELEASE / (STEM + ".manifest.json")).write_bytes(manifest_bytes)
    (RELEASE / (STEM + ".sha256")).write_text(
        result["sha256"] + "  " + destination.name + "\n", encoding="utf-8")
    return destination, result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="Verify an existing ZIP without extracting or loading models")
    args = parser.parse_args()
    if args.verify:
        result = verify_archive(args.verify)
    else:
        path, result = build_archive()
        result["path"] = str(path)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
