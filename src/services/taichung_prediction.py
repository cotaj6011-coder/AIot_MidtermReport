"""Portable Taichung models. Inference never loads executable pickle artifacts."""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path


def features(available: float, total: float, observed: datetime, horizon: int) -> list[float]:
    local = observed.astimezone(timezone(timedelta(hours=8)))
    hour = local.hour + local.minute / 60
    return [available, total, available / max(1, total), math.sin(hour * math.pi / 12),
            math.cos(hour * math.pi / 12), local.weekday(), horizon]


def tree_predict(tree: dict, values: list[float]) -> float:
    node = 0
    while tree["left"][node] != -1:
        node = tree["left"][node] if values[tree["feature"][node]] <= tree["threshold"][node] else tree["right"][node]
    return tree["value"][node]


def interpolate(x: float, xs: list[float], ys: list[float]) -> float:
    import bisect
    index = bisect.bisect_right(xs, x)
    if index == 0: return ys[0]
    if index == len(xs): return ys[-1]
    return ys[index-1] + (ys[index]-ys[index-1]) * (x-xs[index-1]) / (xs[index]-xs[index-1])


class TaichungPredictor:
    def __init__(self, path: Path):
        self.artifact = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def status(self) -> dict:
        if self.artifact is None:
            return {"status": "DISABLED", "evidence_class": "Unknown", "reason": "Taichung model artifact unavailable"}
        return {"status": "EXPERIMENTAL", "evidence_class": "Predicted", "model_version": self.artifact["version"],
                "production_go": False, "reason": "短期歷史資料研究模型；來源更新時間未驗證，尚未達正式上線品質門檻。"}

    def predict(self, candidate: dict, horizon: int, issued_at: datetime) -> dict:
        status = self.status()
        if self.artifact is None: return status
        if candidate["source_type"] != "roadside" or candidate.get("space_type", "general") != "general":
            return {"status": "UNSUPPORTED", "evidence_class": "Unknown", "reason": "模型僅訓練臺中一般路邊車格；路外燈號無數值 Ground Truth。"}
        if horizon not in (30, 60):
            return {"status": "UNSUPPORTED", "evidence_class": "Unknown", "reason": "僅支援抵達時間 +30 或 +60 分鐘。"}
        model = self.artifact["horizons"][str(horizon)]
        observed = datetime.fromisoformat(candidate["observed_at"])
        age = (issued_at-observed).total_seconds()/60
        if age > 10 or age < 0 or candidate.get("observed_fault_spaces", 0):
            return {"status": "UNAVAILABLE_QUALITY", "evidence_class": "Unknown", "reason": "抵達預測需要十分鐘內且無故障感測器的觀測。"}
        # An offline replay before training ended must not silently use future knowledge.
        if issued_at <= datetime.fromisoformat(self.artifact["evaluation_end"]):
            return {"status": "UNAVAILABLE_AS_OF", "evidence_class": "Unknown", "reason": "查詢時間早於模型評估結束，避免回測使用未來資料。"}
        available, total = candidate["observed_available_spaces"], candidate["total_spaces"]
        vector = features(available, total, issued_at, horizon)
        predicted = available if model["regression_kind"] == "persistence" else tree_predict(model["regression"], vector)
        risk = interpolate(tree_predict(model["risk"], vector), model["calibration"]["x"], model["calibration"]["y"])
        return {**status, "horizon_minutes": horizon, "target_time": (issued_at + timedelta(minutes=horizon)).isoformat(),
                "feature_observed_at": observed.isoformat(), "predicted_available_spaces": round(max(0, min(total, predicted)), 2),
                "feature_age_minutes": round(age, 2), "freshness_assumption": "Latest observation is a proxy for current occupancy (at most ten minutes old).",
                "full_probability": round(risk, 6), "risk_threshold": model["risk_threshold"],
                "high_risk": risk >= model["risk_threshold"], "full_definition": "available_spaces == 0",
                "test_metrics": model["test_metrics"]}
