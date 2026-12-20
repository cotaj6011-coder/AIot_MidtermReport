from __future__ import annotations

import math


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    value = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


PREFERENCE_WEIGHTS: dict[str, tuple[float, float]] = {
    "balanced": (0.7, 0.3),
    "closer": (0.85, 0.15),
    "more_spaces": (0.5, 0.5),
}


def rank_information_candidate(
    candidate: dict,
    effective_radius_km: float,
    preference_bias: str = "balanced",
) -> dict:
    """Score a parking candidate using distance, availability, quality, and preference weights."""
    normalized_bias = preference_bias if preference_bias in PREFERENCE_WEIGHTS else "balanced"
    w_proximity, w_availability = PREFERENCE_WEIGHTS[normalized_bias]
    distance = candidate["distance_km"]
    proximity = max(0.0, 1.0 - distance / max(effective_radius_km, 0.001))
    availability_component = 0.0
    if candidate["source_type"] == "roadside" and candidate["total_spaces"]:
        availability_component = candidate["observed_available_spaces"] / candidate["total_spaces"]
    quality_penalty = 0.2 if candidate["quality_flags"] else 0.0
    score = w_proximity * proximity + w_availability * availability_component - quality_penalty
    return {**candidate, "rank_score": round(score, 6),
            "rank_explanation": {
                "proximity_component": round(w_proximity * proximity, 6),
                "observed_availability_component": round(w_availability * availability_component, 6),
                "quality_penalty": quality_penalty,
                "preference_bias": normalized_bias,
                "weights": f"{w_proximity:.2f}/{w_availability:.2f}",
                "note": "Roadside availability is observed at capture time; off-street color is not numeric availability."
            }}

