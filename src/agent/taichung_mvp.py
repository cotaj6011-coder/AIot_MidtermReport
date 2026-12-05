from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.connectors.taichung_snapshot import Snapshot
from src.domain_rules.taichung_ranking import haversine_km, rank_information_candidate


@dataclass(frozen=True)
class Intent:
    destination_label: str
    latitude: float
    longitude: float
    radius_km: float = 1.0
    parking_type: str = "any"
    max_budget: float | None = None
    max_walk_km: float | None = None
    top_k: int = 5
    require_known_fee: bool = False


@dataclass(frozen=True)
class ToolSpec:
    name: str
    source_type: str
    capability: str
    fetch: Callable[[], Snapshot]


@dataclass(frozen=True)
class InformationAgentResult:
    status: str
    intent: dict | None
    recommendations: tuple[dict, ...]
    limitations: tuple[str, ...]
    trace: tuple[dict, ...]
    replans: int
    query_id: str


def parse_intent(query: dict | str) -> Intent:
    if isinstance(query, str):
        coordinates = re.search(r"(-?\d{2,3}\.\d+)\s*[,，]\s*(-?\d{2,3}\.\d+)", query)
        if not coordinates:
            raise ValueError("destination coordinates are required; geocoding is not configured")
        data: dict = {"latitude": float(coordinates.group(1)), "longitude": float(coordinates.group(2)),
                      "destination_label": query[:80]}
        radius = re.search(r"(\d+(?:\.\d+)?)\s*(公里|km|公尺|m)", query, re.I)
        if radius:
            value = float(radius.group(1)); data["radius_km"] = value / 1000 if radius.group(2) in {"公尺", "m"} else value
        data["parking_type"] = "roadside" if "路邊" in query else "offstreet" if "路外" in query else "any"
        budget = re.search(r"(?:預算|預算上限|\$)\s*(\d+(?:\.\d+)?)", query)
        if budget: data["max_budget"] = float(budget.group(1))
        walk = re.search(r"步行\s*(\d+(?:\.\d+)?)\s*(公里|km|公尺|m)", query, re.I)
        if walk:
            value = float(walk.group(1)); data["max_walk_km"] = value / 1000 if walk.group(2) in {"公尺", "m"} else value
    elif isinstance(query, dict):
        destination = query.get("destination", {})
        data = {**query}
        if isinstance(destination, dict):
            data.setdefault("latitude", destination.get("lat")); data.setdefault("longitude", destination.get("lng"))
            data.setdefault("destination_label", destination.get("label", "provided coordinates"))
    else:
        raise ValueError("query must be a mapping or text")
    if data.get("latitude") is None or data.get("longitude") is None:
        raise ValueError("destination latitude and longitude are required")
    latitude, longitude = float(data["latitude"]), float(data["longitude"])
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180): raise ValueError("destination coordinates are out of range")
    aliases = {"路邊": "roadside", "路外": "offstreet", "全部": "any"}
    parking_type = aliases.get(str(data.get("parking_type", "any")).lower(), str(data.get("parking_type", "any")).lower())
    if parking_type not in {"any", "roadside", "offstreet"}: raise ValueError("parking_type must be any, roadside, or offstreet")
    radius = float(data.get("radius_km", 1.0)); walk = data.get("max_walk_km")
    if radius <= 0 or (walk is not None and float(walk) <= 0): raise ValueError("radius and walking limit must be positive")
    return Intent(str(data.get("destination_label", "provided coordinates")), latitude, longitude,
                  radius, parking_type, float(data["max_budget"]) if data.get("max_budget") is not None else None,
                  float(walk) if walk is not None else None, max(1, min(20, int(data.get("top_k", 5)))),
                  bool(data.get("require_known_fee", False)))


class TaichungInformationAgent:
    def __init__(self, registry: dict[str, ToolSpec], decision_log: Path | None = None,
                 max_capture_age_minutes: int = 30, max_retries: int = 1):
        self.registry, self.decision_log = registry, decision_log
        self.max_capture_age_minutes, self.max_retries = max_capture_age_minutes, max_retries
        self._cache: dict[str, InformationAgentResult] = {}

    @staticmethod
    def prediction_interface() -> dict:
        return {"status": "DISABLED", "evidence_class": "Unknown",
                "reason": "Taichung history and Ground Truth have not passed Go/No-Go; New Taipei models are not transferable."}

    def run(self, query: dict | str, now: datetime | None = None) -> InformationAgentResult:
        now = now or datetime.now(timezone.utc)
        query_id = hashlib.sha256(json.dumps(query, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]
        if query_id in self._cache:
            cached = self._cache[query_id]
            result = replace(cached, trace=cached.trace + ({"stage": "cache", "action": "reuse_decision",
                "reason": "identical query; source tools were not called again"},))
            self._write_log(result); return result
        trace: list[dict] = [{"stage": "intent", "action": "parse", "query_id": query_id}]
        try: intent = parse_intent(query)
        except ValueError as error:
            trace.append({"stage": "human_in_the_loop", "action": "request_clarification", "reason": str(error)})
            result = InformationAgentResult("human_review_required", None, (), (str(error),), tuple(trace), 0, query_id)
            self._write_log(result); return result
        trace.append({"stage": "intent", "action": "validated", "intent": asdict(intent)})
        selected_types = [intent.parking_type] if intent.parking_type != "any" else ["roadside", "offstreet"]
        plan = [tool for tool in self.registry.values() if tool.source_type in selected_types]
        plan.sort(key=lambda item: selected_types.index(item.source_type))
        trace.append({"stage": "planning", "action": "select_tools", "tools": [tool.name for tool in plan],
                      "reason": f"parking_type={intent.parking_type}"})
        snapshots: list[Snapshot] = []; replans = 0
        for tool in plan:
            success = False
            for attempt in range(self.max_retries + 1):
                trace.append({"stage": "tool_selection", "tool": tool.name, "attempt": attempt + 1, "capability": tool.capability})
                try:
                    snapshot = tool.fetch(); snapshots.append(snapshot); success = True
                    trace.append({"stage": "tool_result", "tool": tool.name, "status": "ok", "records": len(snapshot.records), "sha256": snapshot.sha256}); break
                except Exception as error:
                    trace.append({"stage": "tool_result", "tool": tool.name, "status": "error", "error": type(error).__name__})
            if not success:
                replans += 1; trace.append({"stage": "replan", "action": "continue_with_remaining_sources", "failed_tool": tool.name})
        if not snapshots:
            trace.append({"stage": "human_in_the_loop", "action": "abstain", "reason": "all selected sources failed"})
            result = InformationAgentResult("human_review_required", asdict(intent), (), ("No verified Taichung snapshot is available.",), tuple(trace), replans, query_id)
            self._cache[query_id] = result; self._write_log(result); return result
        candidates: list[dict] = []
        limitations = {"Source update time and source freshness are UNVERIFIED.", "Distances are straight-line estimates, not walking-route distances.",
                       "Observed snapshot status is not arrival-time availability.", "Future 30/60-minute Taichung availability and full probability are disabled."}
        for snapshot in snapshots:
            age = max(0.0, (now.astimezone(timezone.utc) - snapshot.observed_at.astimezone(timezone.utc)).total_seconds() / 60)
            flags = list(snapshot.quality.get("flags", []))
            if snapshot.source_updated_at is None and "source_timestamp_unavailable" not in flags: flags.append("source_timestamp_unavailable")
            if not snapshot.quality.get("valid", False):
                trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "reject", "reason": "capture quality invalid"}); continue
            if age > self.max_capture_age_minutes:
                trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "reject", "reason": "capture_stale", "capture_age_minutes": round(age, 2)}); continue
            trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "pass_with_limitations", "capture_age_minutes": round(age, 2), "source_freshness": "UNVERIFIED", "flags": flags})
            candidates.extend(self._roadside_candidates(snapshot, flags) if snapshot.source == "roadside" else self._offstreet_candidates(snapshot, flags))
        effective_radius = min(intent.radius_km, intent.max_walk_km) if intent.max_walk_km is not None else intent.radius_km
        filtered = []
        for candidate in candidates:
            distance = haversine_km(intent.latitude, intent.longitude, candidate["latitude"], candidate["longitude"])
            if distance > effective_radius: continue
            candidate = {**candidate, "distance_km": round(distance, 6), "distance_evidence_class": "Estimated",
                         "fee": {"value": None, "evidence_class": "Unknown"}, "business_hours": {"value": None, "evidence_class": "Unknown"},
                         "budget_constraint": "UNKNOWN_NOT_VERIFIED" if intent.max_budget is not None else "NOT_REQUESTED",
                         "future_availability": self.prediction_interface()}
            if intent.require_known_fee and intent.max_budget is not None: continue
            filtered.append(rank_information_candidate(candidate, effective_radius))
        trace.append({"stage": "domain_rules", "action": "filter_and_rank", "input_candidates": len(candidates), "within_constraints": len(filtered),
                      "effective_radius_km": effective_radius, "unknown_fee_policy": "exclude" if intent.require_known_fee else "retain_with_warning"})
        filtered.sort(key=lambda item: (-item["rank_score"], item["distance_km"], item["entity_key"]))
        if not filtered:
            trace.append({"stage": "human_in_the_loop", "action": "no_candidate", "reason": "no verified candidate satisfies constraints"})
            result = InformationAgentResult("no_candidates", asdict(intent), (), tuple(sorted(limitations)), tuple(trace), replans, query_id)
        else:
            trace.append({"stage": "decision", "action": "recommend_observed_resources", "count": min(intent.top_k, len(filtered)), "prediction_used": False})
            result = InformationAgentResult("ok", asdict(intent), tuple(filtered[:intent.top_k]), tuple(sorted(limitations)), tuple(trace), replans, query_id)
        self._cache[query_id] = result; self._write_log(result); return result

    @staticmethod
    def _roadside_candidates(snapshot: Snapshot, base_flags: list[str]) -> list[dict]:
        groups: dict[str, list[dict]] = defaultdict(list)
        for row in snapshot.records:
            try:
                lat, lng = float(row["Lat"]), float(row["Lng"])
                if -90 <= lat <= 90 and -180 <= lng <= 180: groups[str(row["Section_ID"])].append({**row, "_lat": lat, "_lng": lng})
            except (KeyError, TypeError, ValueError): pass
        output = []
        for section, rows in groups.items():
            statuses = [str(row.get("status", "unknown")) for row in rows]
            available, occupied, fault = statuses.count("0"), statuses.count("1"), statuses.count("2")
            flags = list(base_flags)
            if "service_status_unavailable" not in flags: flags.append("service_status_unavailable")
            if fault: flags.append("fault_spaces_present")
            if len(statuses) != available + occupied + fault: flags.append("unknown_status_present")
            output.append({"entity_key": f"roadside:{section}", "display_name": f"路段 {section}", "source_type": "roadside",
                "latitude": sum(row["_lat"] for row in rows) / len(rows), "longitude": sum(row["_lng"] for row in rows) / len(rows),
                "total_spaces": len(rows), "observed_available_spaces": available, "observed_occupied_spaces": occupied,
                "observed_fault_spaces": fault, "availability_evidence_class": "Observed", "observed_at": snapshot.observed_at.isoformat(),
                "service_status": {"value": None, "evidence_class": "Unknown"},
                "source_updated_at": snapshot.source_updated_at, "source_freshness": "UNVERIFIED", "raw_path": snapshot.raw_path,
                "payload_sha256": snapshot.sha256, "quality_flags": flags})
        return output

    @staticmethod
    def _offstreet_candidates(snapshot: Snapshot, base_flags: list[str]) -> list[dict]:
        output = []
        for row in snapshot.records:
            try:
                lat, lng = float(row["Lat"]), float(row["Lng"])
                if not (-90 <= lat <= 90 and -180 <= lng <= 180): continue
                total = int(row["TotalCar"]) if str(row.get("TotalCar", "")).isdigit() else None
            except (KeyError, TypeError, ValueError): continue
            flags = list(base_flags)
            if "service_status_unavailable" not in flags: flags.append("service_status_unavailable")
            output.append({"entity_key": f"offstreet:{row.get('ID')}", "display_name": str(row.get("Position") or f"停車場 {row.get('ID')}"),
                "source_type": "offstreet", "latitude": lat, "longitude": lng, "total_spaces": total,
                "observed_available_spaces": None, "availability_evidence_class": "Unknown",
                "observed_status_signal": {"value": row.get("AvailableCarRGB"), "evidence_class": "Observed", "meaning": "raw color code; not numeric count"},
                "service_status": {"value": None, "evidence_class": "Unknown"},
                "observed_at": snapshot.observed_at.isoformat(), "source_updated_at": snapshot.source_updated_at, "source_freshness": "UNVERIFIED",
                "raw_path": snapshot.raw_path, "payload_sha256": snapshot.sha256, "quality_flags": flags})
        return output

    def _write_log(self, result: InformationAgentResult) -> None:
        if self.decision_log is None: return
        self.decision_log.parent.mkdir(parents=True, exist_ok=True)
        with self.decision_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(result), ensure_ascii=False, separators=(",", ":")) + "\n")

