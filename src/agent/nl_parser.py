"""Deterministic natural-language intent parser and Generative UI builder for ParkLens."""
from __future__ import annotations

import re
from typing import Any

TAICHUNG_LANDMARKS: list[tuple[tuple[str, ...], dict[str, Any]]] = [
    (("臺中市政府", "台中市政府", "市政府"), {"label": "臺中市政府", "lat": 24.1618, "lng": 120.6466}),
    (("逢甲夜市", "逢甲大學", "逢甲"), {"label": "逢甲夜市", "lat": 24.1790, "lng": 120.6466}),
    (("勤美誠品", "草悟道", "勤美"), {"label": "勤美誠品綠園道", "lat": 24.1510, "lng": 120.6638}),
    (("臺中火車站", "台中火車站", "火車站", "臺中車站", "台中車站"), {"label": "臺中火車站", "lat": 24.1369, "lng": 120.6850}),
    (("一中商圈", "一中街", "一中"), {"label": "一中街商圈", "lat": 24.1497, "lng": 120.6848}),
    (("國立中興大學", "中興大學", "興大"), {"label": "國立中興大學", "lat": 24.1235, "lng": 120.6753}),
    (("臺中國家歌劇院", "國家歌劇院", "歌劇院"), {"label": "臺中國家歌劇院", "lat": 24.1627, "lng": 120.6403}),
    (("高鐵台中站", "台中高鐵", "高鐵臺中站"), {"label": "高鐵臺中站", "lat": 24.1120, "lng": 120.6157}),
]

DEFAULT_DESTINATION: dict[str, Any] = {"label": "臺中市政府", "lat": 24.1618, "lng": 120.6466}


def _match_destination(prompt: str, fallback: dict[str, Any] | None) -> tuple[dict[str, Any], bool]:
    for aliases, dest in TAICHUNG_LANDMARKS:
        if any(alias in prompt for alias in aliases):
            return dict(dest), True
    if fallback and {"label", "lat", "lng"}.issubset(fallback):
        return {"label": str(fallback["label"]), "lat": float(fallback["lat"]), "lng": float(fallback["lng"])}, False
    return dict(DEFAULT_DESTINATION), False


def parse_nl_query(prompt: str, fallback_destination: dict[str, Any] | None = None) -> dict[str, Any]:
    """Parse a Traditional Chinese/mixed natural-language parking request into AgentQuery parameters."""
    text = (prompt or "").strip()
    destination, landmark_matched = _match_destination(text, fallback_destination)
    signals: list[str] = [f"目的地：{destination['label']}" + ("" if landmark_matched else "（沿用目前座標）")]

    explicit_time_mentioned = False
    if re.search(r"60\s*分鐘|1\s*小時|一小時|1\s*hr", text, re.IGNORECASE):
        arrival_minutes = 60
        explicit_time_mentioned = True
        signals.append("抵達：60 分鐘後（研究預測）")
    elif re.search(r"30\s*分鐘|半小時|0\.5\s*小時", text, re.IGNORECASE):
        arrival_minutes = 30
        explicit_time_mentioned = True
        signals.append("抵達：30 分鐘後（研究預測）")
    else:
        arrival_minutes = 0
        if re.search(r"現在|馬上|立刻|當下", text):
            explicit_time_mentioned = True
        signals.append("抵達：現在（即時觀測）")

    if re.search(r"機車|摩托車|重機|scooter|motorcycle", text, re.IGNORECASE):
        vehicle_type = "motorcycle"
        signals.append("車種：機車")
    else:
        vehicle_type = "car"
        signals.append("車種：汽車")

    if re.search(r"身障|殘障|無障礙|輪椅", text):
        space_type = "accessible"
        signals.append("車格：身障")
    elif re.search(r"親子|婦幼|孕婦", text):
        space_type = "family"
        signals.append("車格：親子")
    elif re.search(r"電動車|充電|\bEV\b", text, re.IGNORECASE):
        space_type = "electric"
        signals.append("車格：電動車")
    else:
        space_type = "general"

    has_roadside = "路邊" in text
    has_offstreet = "路外" in text or "停車場" in text
    if has_roadside and not has_offstreet:
        parking_type = "roadside"
        signals.append("類型：僅路邊")
    elif has_offstreet and not has_roadside:
        parking_type = "offstreet"
        signals.append("類型：僅路外")
    else:
        parking_type = "any"

    budget_match = re.search(r"(?:預算\s*(?:上限|不超過|最高|在)?\s*(\d+)|(\d+)\s*(?:元|塊))", text)
    max_budget: float | None = None
    require_known_fee = False
    if budget_match:
        raw_budget = budget_match.group(1) or budget_match.group(2)
        max_budget = float(raw_budget)
        require_known_fee = not ("包含未知費率" in text or "不限未知費率" in text)
        signals.append(f"預算：≤ {int(max_budget)} 元/時" + ("（排除未知費率）" if require_known_fee else ""))

    km_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:公里|km)", text, re.IGNORECASE)
    m_match = re.search(r"(\d+)\s*(?:公尺|m\b)", text, re.IGNORECASE)
    if km_match:
        max_walk_km = max(0.1, min(10.0, round(float(km_match.group(1)), 2)))
    elif m_match:
        max_walk_km = max(0.1, min(10.0, round(float(m_match.group(1)) / 1000.0, 2)))
    else:
        max_walk_km = 1.0
    radius_km = max(1.0, max_walk_km)
    if km_match or m_match:
        signals.append(f"步行上限：{max_walk_km} km")

    walking_mode = "pedestrian_route" if re.search(r"實際步行|步行路線|路線驗證", text) else "straight_line"
    if walking_mode == "pedestrian_route":
        signals.append("路線：Valhalla 實際步行驗證")

    return {
        "query": {
            "destination": destination,
            "radius_km": radius_km,
            "max_walk_km": max_walk_km,
            "parking_type": parking_type,
            "max_budget": max_budget,
            "require_known_fee": require_known_fee,
            "arrival_minutes": arrival_minutes,
            "vehicle_type": vehicle_type,
            "space_type": space_type,
            "walking_mode": walking_mode,
            "require_available_now": arrival_minutes == 0,
            "top_k": 10,
        },
        "matched_signals": signals,
        "landmark_matched": landmark_matched,
        "needs_destination_clarification": not landmark_matched and fallback_destination is None,
        "explicit_time_mentioned": explicit_time_mentioned,
    }


def _build_timeline_steps(trace: list[dict[str, Any]], has_prediction: bool) -> list[dict[str, str]]:
    has_error = any(step.get("stage") == "tool_result" and step.get("status") == "error" for step in trace)
    quality_steps = [step for step in trace if step.get("stage") == "quality_gate"]
    any_quality_pass = any(step.get("status") != "reject" for step in quality_steps)
    any_quality_reject = any(step.get("status") == "reject" for step in quality_steps)
    decision_steps = [step for step in trace if step.get("stage") == "decision"]

    quality_status = "pass" if any_quality_pass and not any_quality_reject else ("warn" if any_quality_pass else "reject")
    return [
        {"label": "1. 意圖解析", "detail": "解析地點、時間、車種與預算", "status": "pass"},
        {"label": "2. 工具調用", "detail": "動態讀取路邊／路外來源", "status": "warn" if has_error else "pass"},
        {"label": "3. 品質閘門", "detail": "檢查過期門檻與異常標記", "status": quality_status},
        {"label": "4. 風險推論", "detail": "Isotonic 校準＋抵達預測" if has_prediction else "純快照觀測／未啟用預測", "status": "pass" if has_prediction else "warn"},
        {"label": "5. 決策輸出", "detail": f"回傳 {decision_steps[0].get('count', 0)} 個排序候選" if decision_steps else "證據不足拒絕猜測", "status": "pass" if decision_steps else "reject"},
    ]


def build_generative_ui_blocks(prompt: str, parsed: dict[str, Any], agent_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate dynamic UI block specifications driven by query intent and verified agent outputs."""
    recommendations = list(agent_payload.get("recommendations") or [])
    trace = list(agent_payload.get("trace") or [])
    status = str(agent_payload.get("status") or "unknown")
    top = recommendations[:5]
    has_prediction = any(
        isinstance((item.get("future_availability") or {}).get("full_probability"), (int, float))
        for item in recommendations
    )

    if agent_payload.get("agent_summary"):
        summary_text = str(agent_payload["agent_summary"])
    elif recommendations:
        lead = recommendations[0]
        lead_dist = (
            f"{lead['walking_route']['distance_km']:.2f} km 步行"
            if lead.get("walking_route") else f"{lead['distance_km']:.2f} km 直線"
        )
        summary_text = (
            f"針對「{prompt}」自主完成 {len(trace)} 步決策，篩選出 {len(recommendations)} 個符合條件且通過品質閘門的候選；"
            f"首選為「{lead['display_name']}」（{lead_dist}）。"
        )
    else:
        summary_text = (
            f"針對「{prompt}」已完成 {len(trace)} 步檢核，但無候選同時滿足條件與品質閘門；"
            "Agent 依設計原則拒絕填造車位並觸發人工介入調整。"
        )

    blocks: list[dict[str, Any]] = [
        {
            "type": "executive_summary",
            "title": "Agent 任務解析與結論摘要",
            "summary": summary_text,
            "chips": list(parsed.get("matched_signals") or []),
            "status": status,
            "mode": str(agent_payload.get("mode") or "CURRENT_DATA_CHECK"),
        },
        {
            "type": "execution_timeline",
            "title": "Agent 多步驟自主執行流程",
            "steps": _build_timeline_steps(trace, has_prediction),
        },
    ]

    if top:
        if has_prediction:
            chart_items = []
            for item in top:
                prob = (item.get("future_availability") or {}).get("full_probability")
                pct = round(float(prob) * 100, 1) if isinstance(prob, (int, float)) else 0.0
                chart_items.append({
                    "entity_key": item["entity_key"],
                    "display_name": item["display_name"],
                    "value": pct,
                    "label": f"{pct:.1f}%" if isinstance(prob, (int, float)) else "無預測",
                    "high_risk": bool((item.get("future_availability") or {}).get("high_risk")),
                    "distance_km": item["distance_km"],
                })
            blocks.append({
                "type": "risk_comparison_chart",
                "title": "Top 候選滿位風險比較（動態視覺化）",
                "metric": "full_probability",
                "items": chart_items,
            })
        else:
            chart_items = [
                {
                    "entity_key": item["entity_key"],
                    "display_name": item["display_name"],
                    "value": int(item.get("observed_available_spaces") or 0),
                    "label": (
                        f"{item['observed_available_spaces']} 格"
                        if item.get("observed_available_spaces") is not None
                        else f"燈號 {(item.get('observed_status_signal') or {}).get('value') or '未知'}"
                    ),
                    "high_risk": False,
                    "distance_km": item["distance_km"],
                }
                for item in top
            ]
            blocks.append({
                "type": "risk_comparison_chart",
                "title": "Top 候選即時觀測剩餘車位比較",
                "metric": "observed_available_spaces",
                "items": chart_items,
            })

        matrix_items = []
        for item in top:
            fee = item.get("fee") or {}
            future = item.get("future_availability") or {}
            prob = future.get("full_probability")
            future_status = str(future.get("status") or "")
            if isinstance(prob, (int, float)):
                risk_text = f"滿位 {float(prob) * 100:.1f}%"
            elif future_status == "UNSUPPORTED":
                risk_text = "路外僅燈號（不預測）" if item.get("source_type") == "offstreet" else "此車格／車種無預測"
            elif future_status == "DISABLED":
                risk_text = "未啟用預測"
            else:
                risk_text = "僅即時觀測"
            matrix_items.append({
                "entity_key": item["entity_key"],
                "display_name": item["display_name"],
                "source_type": item["source_type"],
                "fee_text": f"{int(round(float(fee['value'])))} 元/時" if fee.get("value") is not None else "費率未知",
                "fee_evidence": str(fee.get("evidence_class") or "Unknown"),
                "distance_text": (
                    f"{item['walking_route']['distance_km']:.2f} km ({item['walking_route']['duration_minutes']} 分)"
                    if item.get("walking_route") else f"{item['distance_km']:.2f} km 直線"
                ),
                "rank_score": round(float(item["rank_score"]), 2),
                "risk_text": risk_text,
            })
        blocks.append({
            "type": "fee_walk_matrix",
            "title": "費用、距離與排序依據比較",
            "items": matrix_items,
        })
    else:
        review = agent_payload.get("review_action") or {}
        followup = agent_payload.get("followup_question") or {}
        hitl_block: dict[str, Any] = {
            "type": "hitl_recovery",
            "title": "證據不足／無符合條件候選（人工介入建議）",
            "instruction": str(followup.get("question") or review.get("instruction") or "建議放寬搜尋半徑、預算或改查一般車格後再次送出。"),
            "reasons": list(agent_payload.get("rejected_reasons") or []),
        }
        if isinstance(followup.get("options"), list) and followup["options"]:
            hitl_block["options"] = followup["options"]
        blocks.append(hitl_block)

    return blocks
