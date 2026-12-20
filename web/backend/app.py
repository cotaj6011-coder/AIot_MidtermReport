from __future__ import annotations

import hashlib
import json
import hmac
import os
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.agent.nl_parser import build_generative_ui_blocks, parse_nl_query
from src.agent.taichung_mvp import TaichungInformationAgent, ToolSpec
from src.connectors.taichung_snapshot import TaichungSnapshotConnector
from tools.monitor_taichung import build_status
from src.services.taichung_refresh import TaichungRefreshCoordinator
from src.services.taichung_prediction import TaichungPredictor
from src.services.pedestrian_routes import PedestrianRouter

ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "data/taichung_capture/capture.sqlite3"
DIST = ROOT / "web/frontend/dist"
POLICY = json.loads((ROOT / "config/taichung_quality_policy.json").read_text(encoding="utf-8"))
HARD_STALE_MINUTES = int(POLICY["freshness"]["hard_stale_minutes"])
REFRESH_COORDINATOR = TaichungRefreshCoordinator.from_project(ROOT)
PREDICTOR = TaichungPredictor(ROOT / "models/taichung/portable_model.json")
WALKING_ROUTER = PedestrianRouter()
FEE_PATH = ROOT / "config/taichung_fee_catalog.json"
FEE_CATALOG = json.loads(FEE_PATH.read_text(encoding="utf-8")) if FEE_PATH.exists() else {}
DEPLOYMENT_MODE = os.getenv("TAICHUNG_DEPLOYMENT_MODE", "local")
ALLOWED_ORIGINS = [value.strip() for value in os.getenv(
    "TAICHUNG_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if value.strip()]
ALLOWED_HOSTS = [value.strip() for value in os.getenv(
    "TAICHUNG_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver"
).split(",") if value.strip()]


class Destination(BaseModel):
    label: str = Field(min_length=1, max_length=160)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class AgentQuery(BaseModel):
    destination: Destination
    radius_km: float = Field(default=1.0, gt=0, le=10)
    parking_type: str = Field(default="any", pattern="^(any|roadside|offstreet)$")
    max_budget: float | None = Field(default=None, ge=0)
    max_walk_km: float | None = Field(default=None, gt=0, le=10)
    top_k: int = Field(default=8, ge=1, le=20)
    require_known_fee: bool = False
    replay_at_snapshot: bool = False
    refresh_if_stale: bool = True
    arrival_minutes: int = Field(default=0, ge=0, le=60)
    vehicle_type: str = Field(default="car", pattern="^(car|motorcycle)$")
    space_type: str = Field(default="general", pattern="^(general|accessible|family|electric)$")
    walking_mode: str = Field(default="straight_line", pattern="^(straight_line|pedestrian_route)$")
    previous_query_id: str | None = Field(default=None, pattern="^[a-f0-9]{16}$")
    excluded_entity_keys: list[str] = Field(default_factory=list, max_length=20)
    require_available_now: bool = False
    preference_bias: str = Field(default="balanced", pattern="^(balanced|closer|more_spaces)$")
    replan_reason: str | None = Field(default=None, max_length=200)


class NaturalLanguageQuery(BaseModel):
    prompt: str = Field(min_length=2, max_length=300)
    fallback_destination: Destination | None = None
    replay_at_snapshot: bool = False
    refresh_if_stale: bool = True
    previous_query_id: str | None = Field(default=None, pattern="^[a-f0-9]{16}$")
    excluded_entity_keys: list[str] = Field(default_factory=list, max_length=20)
    preference_bias: str = Field(default="balanced", pattern="^(balanced|closer|more_spaces)$")
    require_explicit_destination: bool = False


class RefreshRequest(BaseModel):
    source: str = Field(default="all", pattern="^(all|roadside|offstreet)$")


def _registry(connector: TaichungSnapshotConnector | None = None) -> dict[str, ToolSpec]:
    connector = connector or TaichungSnapshotConnector(ROOT, DATABASE)
    return {
        "taichung_roadside_snapshot": ToolSpec(
            "taichung_roadside_snapshot", "roadside", "verified persisted roadside snapshot",
            lambda: connector.fetch("roadside"),
        ),
        "taichung_offstreet_snapshot": ToolSpec(
            "taichung_offstreet_snapshot", "offstreet", "verified persisted offstreet snapshot",
            lambda: connector.fetch("offstreet"),
        ),
    }


def _snapshot_replay_time() -> datetime:
    connector = TaichungSnapshotConnector(ROOT, DATABASE)
    observed = [connector.fetch(source).observed_at for source in ("roadside", "offstreet")]
    return max(observed).astimezone(timezone.utc)


def _rejection_reasons(trace: list[dict]) -> list[dict]:
    reasons = []
    for entry in trace:
        if entry.get("stage") == "quality_gate" and entry.get("status") == "reject":
            reasons.append({"scope": entry.get("source"), "reason": entry.get("reason")})
        elif entry.get("stage") == "tool_result" and entry.get("status") == "error":
            reasons.append({"scope": entry.get("tool"), "reason": entry.get("error")})
        elif entry.get("stage") == "human_in_the_loop" and entry.get("reason"):
            reasons.append({"scope": "query", "reason": entry.get("reason")})
    return reasons


def _quality_payload(now: datetime | None = None) -> dict:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    status = build_status(DATABASE)
    con = sqlite3.connect(DATABASE)
    try:
        failed = con.execute("SELECT count(*) FROM capture_events WHERE success=0").fetchone()[0]
    finally:
        con.close()
    for name, source in status["sources"].items():
        observed = datetime.fromisoformat(source["latest_observed_at"]).astimezone(timezone.utc)
        age = max(0.0, (now - observed).total_seconds() / 60)
        source["capture_age_minutes"] = round(age, 1)
        threshold = REFRESH_COORDINATOR.policy.source_freshness_minutes.get(name, HARD_STALE_MINUTES)
        source["freshness_threshold_minutes"] = threshold
        source["capture_freshness"] = "STALE" if age > threshold else "CURRENT_CAPTURE"
        source["source_freshness"] = "UNVERIFIED"
    status["failed_capture_events"] = failed
    status["freshness_threshold_minutes"] = HARD_STALE_MINUTES
    status["limitations"] = [
        "來源更新時間缺失，來源 freshness 未驗證。",
        "頁面載入時間不是資料來源更新時間。",
        "Observed 快照不代表抵達時仍有車位。",
    ]
    return status


app = FastAPI(title="臺中停車資訊型 Domain AI Agent API", version="4.0.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def require_local_admin(request: Request, x_admin_token: str | None = Header(default=None)) -> None:
    client = request.client.host if request.client else ""
    if client not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(status_code=403, detail="management endpoint is localhost-only")
    configured = os.getenv("TAICHUNG_ADMIN_TOKEN")
    if configured and (x_admin_token is None or not hmac.compare_digest(configured, x_admin_token)):
        raise HTTPException(status_code=401, detail="invalid management token")


@app.get("/api/health")
def health() -> dict:
    try:
        con = sqlite3.connect(DATABASE)
        database = con.execute("PRAGMA quick_check").fetchone()[0]
        con.close()
    except sqlite3.Error:
        database = "unavailable"
    return {"status": "ok" if database == "ok" else "degraded", "database": database,
            "bind_policy": "public" if DEPLOYMENT_MODE == "public" else "localhost-only",
            "management_policy": "localhost-only", "admin_token_configured": bool(os.getenv("TAICHUNG_ADMIN_TOKEN")),
            "prediction": PREDICTOR.status()}


@app.get("/api/quality")
def quality() -> dict:
    try:
        return _quality_payload()
    except (OSError, sqlite3.Error) as error:
        raise HTTPException(status_code=503, detail=f"quality data unavailable: {type(error).__name__}") from error


@app.get("/api/operations/status")
def operations_status() -> dict:
    try:
        status = _quality_payload()
        status["operations"]["service_health"] = "HEALTHY"
        status["operations"]["bind_policy"] = "public" if DEPLOYMENT_MODE == "public" else "localhost-only"
        status["operations"]["prediction"] = PREDICTOR.status()
        status["operations"]["data_mode"] = "fixed_snapshot" if REFRESH_COORDINATOR.policy.maximum_requests_per_source_per_hour == 0 else "refresh_on_query"
        return status
    except (OSError, sqlite3.Error) as error:
        raise HTTPException(status_code=503, detail=f"operations status unavailable: {type(error).__name__}") from error


DESTINATION_CLARIFICATION_OPTIONS = [
    {"id": "dest_yizhong", "label": "一中街商圈", "patch": {"destination": {"label": "一中街商圈", "lat": 24.1497, "lng": 120.6848}}},
    {"id": "dest_parklane", "label": "勤美誠品綠園道", "patch": {"destination": {"label": "勤美誠品綠園道", "lat": 24.1510, "lng": 120.6638}}},
    {"id": "dest_cityhall", "label": "臺中市政府", "patch": {"destination": {"label": "臺中市政府", "lat": 24.1618, "lng": 120.6466}}},
    {"id": "dest_fengjia", "label": "逢甲夜市", "patch": {"destination": {"label": "逢甲夜市", "lat": 24.1790, "lng": 120.6466}}},
]


def _build_agent_summary(payload: dict, excluded_keys: list[str]) -> str:
    recommendations = payload.get("recommendations") or []
    if recommendations:
        top = recommendations[0]
        if top.get("walking_route"):
            dist_text = f"{top['walking_route']['distance_km']:.2f} km 步行"
        elif top["distance_km"] < 1.0:
            dist_text = f"{int(round(top['distance_km'] * 1000))} 公尺"
        else:
            dist_text = f"{top['distance_km']:.2f} km"
        if top["source_type"] == "roadside" and top.get("observed_available_spaces") is not None:
            avail_text = f"剩 {top['observed_available_spaces']} 格"
        else:
            signal = (top.get("observed_status_signal") or {}).get("value") or "未知"
            avail_text = f"燈號 {signal}"
        prob = (top.get("future_availability") or {}).get("full_probability")
        risk_text = f"、滿位風險 {prob * 100:.0f}%" if isinstance(prob, (int, float)) else ""
        if excluded_keys:
            return f"已排除 {len(excluded_keys)} 處已滿路段並保留原條件，改推「{top['display_name']}」（{dist_text}、{avail_text}{risk_text}）。"
        alt_text = "與 1 個備選" if len(recommendations) > 1 else ""
        return f"已選出首選「{top['display_name']}」（{dist_text}、{avail_text}{risk_text}）{alt_text}。"
    if excluded_keys:
        return f"排除 {len(excluded_keys)} 處已滿路段後，原條件內暫無其他合格車位；請從下方單項調整擇一確認。"
    return "目前條件內無合格車位，請從下方單項調整擇一確認。"


@app.post("/api/agent/query")
def query_agent(request: AgentQuery) -> dict:
    selected_sources = ([request.parking_type] if request.parking_type != "any"
                        else ["roadside", "offstreet"])
    refresh = None
    if not request.replay_at_snapshot and request.refresh_if_stale:
        refresh = REFRESH_COORDINATOR.ensure_fresh(selected_sources)
    agent = TaichungInformationAgent(
        _registry(), ROOT / "logs/phase4_agent_decisions.jsonl",
        max_capture_age_minutes=HARD_STALE_MINUTES,
        source_max_age_minutes=REFRESH_COORDINATOR.policy.source_freshness_minutes,
        fee_catalog=FEE_CATALOG, predictor=PREDICTOR, walking_router=WALKING_ROUTER,
    )
    now = _snapshot_replay_time() if request.replay_at_snapshot else datetime.now(timezone.utc)
    result = agent.run(
        request.model_dump(exclude={"replay_at_snapshot", "refresh_if_stale", "replan_reason"}),
        now=now,
    )
    payload = asdict(result)
    payload["mode"] = "OFFLINE_SNAPSHOT_REPLAY" if request.replay_at_snapshot else "CURRENT_DATA_CHECK"
    payload["replay_disclaimer"] = (
        "離線歷史快照重播，僅供介面與決策流程展示；不是目前或抵達時可用車位。"
        if request.replay_at_snapshot else None
    )
    payload["rejected_reasons"] = _rejection_reasons(list(result.trace))
    payload["response_generated_at"] = datetime.now(timezone.utc).isoformat()
    payload["refresh"] = refresh
    payload["previous_query_id"] = request.previous_query_id
    payload["excluded_entity_keys"] = list(request.excluded_entity_keys)
    payload["preference_bias"] = request.preference_bias
    payload["agent_summary"] = _build_agent_summary(payload, list(request.excluded_entity_keys))
    payload["review_action"] = ({"action": "revise_and_resubmit", "editable_fields": ["destination", "radius_km", "max_budget", "vehicle_type", "space_type"],
                                "instruction": "調整條件後重新查詢；不會略過品質門檻。"}
                               if result.status != "ok" else None)
    return payload


@app.post("/api/agent/nl-query")
def query_agent_nl(request: NaturalLanguageQuery) -> dict:
    fallback = request.fallback_destination.model_dump() if request.fallback_destination else None
    parsed = parse_nl_query(request.prompt, fallback_destination=fallback)
    if request.require_explicit_destination and parsed.get("needs_destination_clarification"):
        payload: dict = {
            "status": "clarification_required",
            "intent": parsed["query"],
            "recommendations": [],
            "limitations": [],
            "trace": [
                {
                    "stage": "nl_intent_parse",
                    "prompt": request.prompt,
                    "matched_signals": parsed["matched_signals"],
                    "parsed_query": parsed["query"],
                },
                {
                    "stage": "human_in_the_loop",
                    "action": "request_destination_clarification",
                    "reason": "missing explicit destination",
                },
            ],
            "replans": 0,
            "query_id": hashlib.sha256(request.prompt.encode("utf-8")).hexdigest()[:16],
            "mode": "OFFLINE_SNAPSHOT_REPLAY" if request.replay_at_snapshot else "CURRENT_DATA_CHECK",
            "replay_disclaimer": (
                "離線歷史快照重播，僅供介面與決策流程展示；不是目前或抵達時可用車位。"
                if request.replay_at_snapshot else None
            ),
            "rejected_reasons": [],
            "response_generated_at": datetime.now(timezone.utc).isoformat(),
            "refresh": None,
            "previous_query_id": request.previous_query_id,
            "excluded_entity_keys": list(request.excluded_entity_keys),
            "preference_bias": request.preference_bias,
            "agent_summary": "找不到你輸入的地點，請先選一個附近熱點或開啟定位。",
            "followup_question": {
                "kind": "destination_clarification",
                "question": "請問要在哪裡附近找車位？",
                "options": DESTINATION_CLARIFICATION_OPTIONS,
            },
            "review_action": None,
            "parsed_query": parsed["query"],
            "matched_signals": parsed["matched_signals"],
        }
        payload["ui_blocks"] = build_generative_ui_blocks(request.prompt, parsed, payload)
        return payload

    agent_query = AgentQuery(
        **parsed["query"],
        excluded_entity_keys=request.excluded_entity_keys,
        preference_bias=request.preference_bias,
        replay_at_snapshot=request.replay_at_snapshot,
        refresh_if_stale=request.refresh_if_stale,
        previous_query_id=request.previous_query_id,
    )
    payload = query_agent(agent_query)
    payload["trace"] = [
        {
            "stage": "nl_intent_parse",
            "prompt": request.prompt,
            "matched_signals": parsed["matched_signals"],
            "parsed_query": parsed["query"],
        },
        *payload["trace"],
    ]
    payload["parsed_query"] = parsed["query"]
    payload["matched_signals"] = parsed["matched_signals"]
    payload["ui_blocks"] = build_generative_ui_blocks(request.prompt, parsed, payload)
    return payload


@app.post("/api/data/refresh", dependencies=[Depends(require_local_admin)])
def refresh_data(request: RefreshRequest) -> dict:
    sources = [request.source] if request.source != "all" else ["roadside", "offstreet"]
    return REFRESH_COORDINATOR.ensure_fresh(sources, force=True)


@app.get("/api/geocode")
def geocode(q: str = Query(min_length=2, max_length=120)) -> dict:
    try:
        response = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "format": "jsonv2", "limit": 5, "countrycodes": "tw"},
            headers={"User-Agent": "TaichungParkingPhase4/1.0 (educational local demo)"},
            timeout=8.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="OpenStreetMap geocoding is temporarily unavailable") from error
    return {
        "provider": "OpenStreetMap Nominatim",
        "results": [
            {"label": row["display_name"], "lat": float(row["lat"]), "lng": float(row["lon"])}
            for row in response.json()
        ],
    }


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        target = DIST / path
        return FileResponse(target if target.is_file() else DIST / "index.html")
