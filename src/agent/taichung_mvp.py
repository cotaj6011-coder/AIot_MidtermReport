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
from src.domain_rules.taichung_ranking import PREFERENCE_WEIGHTS, haversine_km, rank_information_candidate
from src.domain_rules.taichung_constraints import budget_status

RISK_PENALTY_WEIGHTS: dict[str, float] = {
    "balanced": 0.3,
    "more_spaces": 0.4,
    "closer": 0.2,
}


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
    arrival_minutes: int = 0
    vehicle_type: str = "car"
    space_type: str = "general"
    walking_mode: str = "straight_line"
    excluded_entity_keys: tuple[str, ...] = ()
    require_available_now: bool = False
    preference_bias: str = "balanced"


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
    followup_question: dict | None = None


def _parse_excluded_keys(raw: object) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, (list, tuple)):
        raise ValueError("excluded_entity_keys must be a list of strings")
    seen: list[str] = []
    for item in raw:
        key = str(item).strip()
        if key and key not in seen:
            seen.append(key)
    return tuple(seen)


def _format_distance_label(km: float) -> str:
    if km < 1.0:
        return f"{int(round(km * 1000))} 公尺"
    return f"{km:.1f} 公里"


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
    arrival = int(data.get("arrival_minutes", 0))
    vehicle = str(data.get("vehicle_type", "car"))
    space = str(data.get("space_type", "general"))
    walking = str(data.get("walking_mode", "straight_line"))
    excluded_keys = _parse_excluded_keys(data.get("excluded_entity_keys"))
    require_available_now = bool(data.get("require_available_now", False))
    preference_bias = str(data.get("preference_bias", "balanced"))
    if arrival not in {0, 30, 60}: raise ValueError("arrival_minutes must be 0, 30 or 60")
    if vehicle not in {"car", "motorcycle"}: raise ValueError("vehicle_type must be car or motorcycle")
    if space not in {"general", "accessible", "family", "electric"}: raise ValueError("unsupported space_type")
    if walking not in {"straight_line", "pedestrian_route"}: raise ValueError("unsupported walking_mode")
    if preference_bias not in PREFERENCE_WEIGHTS: raise ValueError("unsupported preference_bias")
    return Intent(str(data.get("destination_label", "provided coordinates")), latitude, longitude,
                  radius, parking_type, float(data["max_budget"]) if data.get("max_budget") is not None else None,
                  float(walk) if walk is not None else None, max(1, min(20, int(data.get("top_k", 5)))),
                  bool(data.get("require_known_fee", False)), arrival, vehicle, space, walking,
                  excluded_keys, require_available_now, preference_bias)


class TaichungInformationAgent:
    def __init__(self, registry: dict[str, ToolSpec], decision_log: Path | None = None,
                 max_capture_age_minutes: int = 30, max_retries: int = 1,
                 source_max_age_minutes: dict | None = None, fee_catalog: dict | None = None,
                 predictor=None, walking_router=None):
        self.registry, self.decision_log = registry, decision_log
        self.max_capture_age_minutes, self.max_retries = max_capture_age_minutes, max_retries
        self._cache: dict[str, InformationAgentResult] = {}
        self.source_max_age_minutes = source_max_age_minutes or {}
        self.fee_catalog = fee_catalog or {}
        self.predictor, self.walking_router = predictor, walking_router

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
        if isinstance(query, dict) and query.get("previous_query_id"):
            trace.append({"stage": "human_in_the_loop", "action": "resume_with_revised_constraints", "previous_query_id": query["previous_query_id"]})
        try: intent = parse_intent(query)
        except ValueError as error:
            trace.append({"stage": "human_in_the_loop", "action": "request_clarification", "reason": str(error)})
            result = InformationAgentResult("human_review_required", None, (), (str(error),), tuple(trace), 0, query_id)
            self._write_log(result); return result
        trace.append({"stage": "intent", "action": "validated", "intent": asdict(intent)})
        if intent.excluded_entity_keys:
            trace.append({"stage": "session_state", "action": "exclude_reported_full", "excluded_entity_keys": list(intent.excluded_entity_keys)})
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
        limitations = {"Source update time and source freshness are UNVERIFIED.", "Distances are straight-line estimates, not walking-route distances.",
                       "Observed snapshot status is not arrival-time availability."}
        if intent.arrival_minutes: limitations.add("Arrival forecasts are experimental; availability does not guarantee parking success.")
        valid_snapshots = self._validate_snapshots(snapshots, now, trace)
        if intent.walking_mode == "pedestrian_route" and valid_snapshots:
            limitations.discard("Distances are straight-line estimates, not walking-route distances.")
            limitations.add("Pedestrian routes are checked for the nearest 20 eligible resources; provider failures are excluded.")
        filtered, stats = self._filter_and_rank(valid_snapshots, intent, now, check_routes=True)
        effective_radius = min(intent.radius_km, intent.max_walk_km) if intent.max_walk_km is not None else intent.radius_km
        domain_step = {
            "stage": "domain_rules",
            "action": "filter_and_rank",
            "input_candidates": stats["input_candidates"],
            "within_constraints": len(filtered),
            "effective_radius_km": effective_radius,
            "unknown_fee_policy": "exclude" if intent.require_known_fee else "retain_with_warning",
        }
        if stats["excluded_count"]:
            domain_step["excluded_count"] = stats["excluded_count"]
        if stats["zero_space_filtered"]:
            domain_step["zero_space_filtered"] = stats["zero_space_filtered"]
        if intent.preference_bias != "balanced":
            domain_step["preference_bias"] = intent.preference_bias
        trace.append(domain_step)
        if not filtered:
            trace.append({"stage": "human_in_the_loop", "action": "no_candidate", "reason": "no verified candidate satisfies constraints"})
            followup = self._suggest_followup(intent, valid_snapshots, "no_candidates", now)
            result = InformationAgentResult("no_candidates", asdict(intent), (), tuple(sorted(limitations)), tuple(trace), replans, query_id, followup)
        else:
            trace.append({"stage": "decision", "action": "recommend_resources", "count": min(intent.top_k, len(filtered)), "prediction_used": any(item["future_availability"]["status"] == "EXPERIMENTAL" for item in filtered)})
            followup = self._suggest_followup(intent, valid_snapshots, "ok", now)
            result = InformationAgentResult("ok", asdict(intent), tuple(filtered[:intent.top_k]), tuple(sorted(limitations)), tuple(trace), replans, query_id, followup)
        self._cache[query_id] = result; self._write_log(result); return result

    def _validate_snapshots(self, snapshots: list[Snapshot], now: datetime, trace: list[dict] | None) -> list[tuple[Snapshot, list[str]]]:
        valid: list[tuple[Snapshot, list[str]]] = []
        for snapshot in snapshots:
            age = max(0.0, (now.astimezone(timezone.utc) - snapshot.observed_at.astimezone(timezone.utc)).total_seconds() / 60)
            flags = list(snapshot.quality.get("flags", []))
            if snapshot.source_updated_at is None and "source_timestamp_unavailable" not in flags:
                flags.append("source_timestamp_unavailable")
            if not snapshot.quality.get("valid", False):
                if trace is not None:
                    trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "reject", "reason": "capture quality invalid"})
                continue
            threshold = self.source_max_age_minutes.get(snapshot.source, self.max_capture_age_minutes)
            if age > threshold:
                if trace is not None:
                    trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "reject", "reason": "capture_stale", "capture_age_minutes": round(age, 2)})
                continue
            if trace is not None:
                trace.append({"stage": "quality_gate", "source": snapshot.source, "status": "pass_with_limitations", "capture_age_minutes": round(age, 2), "source_freshness": "UNVERIFIED", "flags": flags})
                trace[-1]["capture_threshold_minutes"] = threshold
            valid.append((snapshot, flags))
        return valid

    def _filter_and_rank(
        self,
        valid_snapshots: list[tuple[Snapshot, list[str]]],
        intent: Intent,
        now: datetime,
        check_routes: bool = True,
    ) -> tuple[list[dict], dict[str, int]]:
        allowed_sources = {intent.parking_type} if intent.parking_type != "any" else {"roadside", "offstreet"}
        candidates: list[dict] = []
        for snapshot, flags in valid_snapshots:
            if snapshot.source not in allowed_sources:
                continue
            candidates.extend(
                self._roadside_candidates(snapshot, flags, intent)
                if snapshot.source == "roadside"
                else self._offstreet_candidates(snapshot, flags, intent)
            )
        effective_radius = min(intent.radius_km, intent.max_walk_km) if intent.max_walk_km is not None else intent.radius_km
        excluded_set = set(intent.excluded_entity_keys)
        if check_routes and intent.walking_mode == "pedestrian_route":
            candidates.sort(key=lambda item: haversine_km(intent.latitude, intent.longitude, item["latitude"], item["longitude"]))
        filtered: list[dict] = []
        routes_checked = 0
        excluded_count = 0
        zero_space_filtered = 0
        risk_weight = RISK_PENALTY_WEIGHTS.get(intent.preference_bias, 0.3)
        for candidate in candidates:
            if candidate["entity_key"] in excluded_set:
                excluded_count += 1
                continue
            if intent.require_available_now and candidate["source_type"] == "roadside":
                if (candidate.get("observed_available_spaces") or 0) <= 0:
                    zero_space_filtered += 1
                    continue
            distance = haversine_km(intent.latitude, intent.longitude, candidate["latitude"], candidate["longitude"])
            if distance > effective_radius:
                continue
            catalog = self.fee_catalog.get("entries", {}).get(candidate["entity_key"], {})
            fee = catalog.get("fees", {}).get(intent.vehicle_type, {"value": None, "evidence_class": "Unknown"})
            # Metadata joins must still identify the same official facility.
            if catalog and catalog.get("name") != candidate["display_name"]:
                fee = {"value": None, "evidence_class": "Unknown"}
            roadside_policy = self.fee_catalog.get("roadside_policy", {}) if candidate["source_type"] == "roadside" else {}
            fee_source = self.fee_catalog.get("source")
            if not catalog and roadside_policy:
                policy_fee = roadside_policy.get("fees", {}).get(intent.vehicle_type)
                if policy_fee:
                    fee = dict(policy_fee)
                    fee_source = roadside_policy.get("source", fee_source)
            business_hours = (
                dict(roadside_policy["business_hours"])
                if candidate["source_type"] == "roadside" and roadside_policy.get("business_hours")
                else {"value": None, "evidence_class": "Unknown"}
            )
            constraint = budget_status(fee, intent.max_budget)
            if constraint == "OVER_BUDGET" or (constraint == "UNKNOWN_NOT_VERIFIED" and intent.require_known_fee):
                continue
            route = None
            if check_routes and intent.walking_mode == "pedestrian_route":
                if routes_checked >= 20:
                    break
                if self.walking_router is None:
                    continue
                routes_checked += 1
                route = self.walking_router(candidate["latitude"], candidate["longitude"], intent.latitude, intent.longitude)
                if route is None or (intent.max_walk_km is not None and route["distance_km"] > intent.max_walk_km):
                    continue
            candidate = {
                **candidate,
                "distance_km": round(distance, 6),
                "distance_evidence_class": "Estimated",
                "walking_route": route,
                "vehicle_type": intent.vehicle_type,
                "space_type": intent.space_type,
                "fee": {**fee, "source": fee_source, "retrieved_at": self.fee_catalog.get("retrieved_at")},
                "business_hours": business_hours,
                "budget_constraint": constraint,
                "future_availability": (
                    self.predictor.predict(candidate, intent.arrival_minutes, now)
                    if self.predictor and intent.arrival_minutes
                    else self.prediction_interface()
                ),
            }
            if self.predictor and not intent.arrival_minutes:
                candidate["future_availability"]["reason"] = "此查詢僅查看觀測；選擇 30 或 60 分鐘後抵達可要求研究預測。"
            filtered.append(rank_information_candidate(candidate, effective_radius, preference_bias=intent.preference_bias))
            if route is not None:
                ranked = rank_information_candidate(
                    {**candidate, "distance_km": route["distance_km"]},
                    effective_radius,
                    preference_bias=intent.preference_bias,
                )
                filtered[-1] = {**ranked, "distance_km": candidate["distance_km"]}
                filtered[-1]["rank_explanation"]["distance_basis"] = "pedestrian_route"
            prediction = candidate["future_availability"]
            if prediction.get("status") == "EXPERIMENTAL":
                penalty = round(risk_weight * prediction["full_probability"], 4)
                filtered[-1]["rank_score"] = round(filtered[-1]["rank_score"] - risk_weight * prediction["full_probability"], 6)
                filtered[-1]["rank_explanation"]["arrival_risk_penalty"] = penalty
        filtered.sort(key=lambda item: (-item["rank_score"], item["distance_km"], item["entity_key"]))
        return filtered, {
            "input_candidates": len(candidates),
            "excluded_count": excluded_count,
            "zero_space_filtered": zero_space_filtered,
        }

    def _suggest_followup(
        self,
        intent: Intent,
        valid_snapshots: list[tuple[Snapshot, list[str]]],
        status: str,
        now: datetime,
    ) -> dict | None:
        if status == "ok":
            if intent.arrival_minutes == 0:
                return {
                    "kind": "arrival_time_check",
                    "question": "現在就要停，還是等一下才到？",
                    "options": [
                        {"id": "arrive_30", "label": "30 分鐘後到（看滿位風險）", "patch": {"arrival_minutes": 30, "require_available_now": False}},
                        {"id": "arrive_60", "label": "60 分鐘後到", "patch": {"arrival_minutes": 60, "require_available_now": False}},
                    ],
                }
            return {
                "kind": "arrival_time_check",
                "question": "要改看現在當下空位嗎？",
                "options": [
                    {"id": "arrive_now", "label": "看現在即時空位", "patch": {"arrival_minutes": 0, "require_available_now": True}},
                ],
            }

        if status != "no_candidates":
            return None

        options: list[dict] = []
        probe_snapshots = list(valid_snapshots)
        if intent.parking_type == "roadside":
            if not any(snap.source == "offstreet" for snap, _ in probe_snapshots):
                extra_snaps: list[Snapshot] = []
                for tool in self.registry.values():
                    if tool.source_type == "offstreet":
                        try:
                            extra_snaps.append(tool.fetch())
                        except Exception:
                            pass
                probe_snapshots.extend(self._validate_snapshots(extra_snaps, now, trace=None))
            off_hits, _ = self._filter_and_rank(probe_snapshots, replace(intent, parking_type="any"), now, check_routes=False)
            if off_hits:
                options.append({"id": "allow_offstreet", "label": "改看路外停車場", "patch": {"parking_type": "any"}})

        effective_radius = min(intent.radius_km, intent.max_walk_km) if intent.max_walk_km is not None else intent.radius_km
        for next_radius in (0.8, 1.5, 2.0, 3.0):
            if next_radius <= effective_radius + 1e-6:
                continue
            expanded_intent = replace(
                intent,
                radius_km=max(intent.radius_km, next_radius),
                max_walk_km=max(intent.max_walk_km, next_radius) if intent.max_walk_km is not None else next_radius,
            )
            radius_hits, _ = self._filter_and_rank(valid_snapshots, expanded_intent, now, check_routes=False)
            if radius_hits:
                options.append({
                    "id": "expand_radius",
                    "label": f"擴大到 {_format_distance_label(next_radius)}",
                    "patch": {"radius_km": max(intent.radius_km, next_radius), "max_walk_km": next_radius},
                })
                break

        if len(options) < 2 and intent.max_budget is not None and valid_snapshots:
            bumped = float(int(round(intent.max_budget + 20)))
            bumped_hits, _ = self._filter_and_rank(valid_snapshots, replace(intent, max_budget=bumped), now, check_routes=False)
            if bumped_hits:
                options.append({
                    "id": "relax_budget",
                    "label": f"預算放寬至 {int(bumped)} 元/時",
                    "patch": {"max_budget": int(bumped)},
                })
            else:
                no_budget_hits, _ = self._filter_and_rank(valid_snapshots, replace(intent, max_budget=None), now, check_routes=False)
                if no_budget_hits:
                    options.append({"id": "relax_budget", "label": "不限預算", "patch": {"max_budget": None}})

        if len(options) < 2 and intent.excluded_entity_keys and valid_snapshots:
            reset_hits, _ = self._filter_and_rank(valid_snapshots, replace(intent, excluded_entity_keys=()), now, check_routes=False)
            if reset_hits:
                options.append({"id": "reset_exclusions", "label": "重新納入已排除路段", "patch": {"excluded_entity_keys": []}})

        if not options:
            return None

        radius_label = _format_distance_label(effective_radius)
        if options[0]["id"] == "allow_offstreet":
            question = f"{radius_label}內沒有符合條件的路邊車位，要改看路外停車場或擴大範圍嗎？" if len(options) > 1 else f"{radius_label}內沒有符合條件的路邊車位，要改看路外停車場嗎？"
        elif options[0]["id"] == "expand_radius":
            question = f"{radius_label}內沒有符合條件的車位，要放寬一項條件試試嗎？"
        else:
            question = "目前條件內找不到符合的車位，要調整哪一項條件？"

        return {"kind": "no_candidates_recovery", "question": question, "options": options[:2]}

    @staticmethod
    def _roadside_candidates(snapshot: Snapshot, base_flags: list[str], intent: Intent | None = None) -> list[dict]:
        if intent and (intent.vehicle_type == "motorcycle" or intent.space_type == "electric"): return []
        space_type = intent.space_type if intent else "general"
        code = {"general": "0", "accessible": "1", "family": "4"}[space_type]
        groups: dict[str, list[dict]] = defaultdict(list)
        for row in snapshot.records:
            if str(row.get("PS_type", "0")) != code: continue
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
                "space_type": space_type,
                "observed_fault_spaces": fault, "availability_evidence_class": "Observed", "observed_at": snapshot.observed_at.isoformat(),
                "service_status": {"value": None, "evidence_class": "Unknown"},
                "source_updated_at": snapshot.source_updated_at, "source_freshness": "UNVERIFIED", "raw_path": snapshot.raw_path,
                "payload_sha256": snapshot.sha256, "quality_flags": flags})
        return output

    @staticmethod
    def _offstreet_candidates(snapshot: Snapshot, base_flags: list[str], intent: Intent | None = None) -> list[dict]:
        if intent and intent.space_type in {"accessible", "family"}: return []
        capacity, signal = ("TotalMotor", "AvailableMotorRGB") if intent and intent.vehicle_type == "motorcycle" else ("TotalCar", "AvailableCarRGB")
        if intent and intent.space_type == "electric":
            if intent.vehicle_type != "car": return []
            capacity, signal = "EvTotal", "EvRGB"
        output = []
        for row in snapshot.records:
            try:
                lat, lng = float(row["Lat"]), float(row["Lng"])
                if not (-90 <= lat <= 90 and -180 <= lng <= 180): continue
                total = int(row[capacity]) if str(row.get(capacity, "")).isdigit() else None
                if total == 0 or (intent and (intent.vehicle_type != "car" or intent.space_type != "general") and total is None): continue
            except (KeyError, TypeError, ValueError): continue
            flags = list(base_flags)
            if "service_status_unavailable" not in flags: flags.append("service_status_unavailable")
            output.append({"entity_key": f"offstreet:{row.get('ID')}", "display_name": str(row.get("Position") or f"停車場 {row.get('ID')}"),
                "source_type": "offstreet", "latitude": lat, "longitude": lng, "total_spaces": total,
                "observed_available_spaces": None, "availability_evidence_class": "Unknown",
                "observed_status_signal": {"value": row.get(signal), "evidence_class": "Observed", "meaning": "raw color code; not numeric count"},
                "service_status": {"value": None, "evidence_class": "Unknown"},
                "observed_at": snapshot.observed_at.isoformat(), "source_updated_at": snapshot.source_updated_at, "source_freshness": "UNVERIFIED",
                "raw_path": snapshot.raw_path, "payload_sha256": snapshot.sha256, "quality_flags": flags})
        return output

    def _write_log(self, result: InformationAgentResult) -> None:
        if self.decision_log is None: return
        self.decision_log.parent.mkdir(parents=True, exist_ok=True)
        with self.decision_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(result), ensure_ascii=False, separators=(",", ":")) + "\n")

