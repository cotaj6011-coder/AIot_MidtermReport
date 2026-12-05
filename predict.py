"""CLI inference for locally trained and hash-verified Phase 2 models."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "models/new_taipei/phase2"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_verified_model(name: str, horizon: int) -> dict:
    model_path = MODEL_DIR / f"{name}_{horizon}.joblib"
    registry = json.loads((MODEL_DIR / "model_registry.json").read_text(encoding="utf-8"))
    expected = registry.get("trusted_local_artifacts", {}).get(model_path.name)
    if not expected or sha256_file(model_path) != expected:
        raise RuntimeError("Model is absent from the trusted local registry or its SHA-256 does not match")
    artifact = joblib.load(model_path)
    if artifact.get("trained_by") != "tools/phase2_pipeline.py" or not artifact.get("trusted_local_artifact"):
        raise RuntimeError("Model metadata is not a trusted Phase 2 artifact")
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["random_forest", "hist_gradient_boosting"], required=True)
    parser.add_argument("--horizon", choices=[30, 60], type=int, required=True)
    parser.add_argument("--input", required=True, help="JSON object containing the documented feature fields")
    args = parser.parse_args()
    artifact = load_verified_model(args.model, args.horizon)
    row = json.loads(args.input)
    frame = pd.DataFrame([row], columns=artifact["features"])
    frame = frame.fillna(artifact["fill_values"])
    missing = [column for column in artifact["features"] if column not in row]
    if missing:
        raise ValueError(f"Missing required features: {missing}")
    prediction = float(artifact["model"].predict(frame)[0])
    total = float(row["total_spaces"])
    print(json.dumps({"predicted_available_spaces": float(np.clip(prediction, 0, total)),
                      "model": args.model, "horizon_minutes": int(row["horizon_minutes"])},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
