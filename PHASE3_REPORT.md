# Phase 3 臺中停車資訊型 Domain AI Agent MVP

## 結論

Phase 3 MVP 已完成並通過測試。Agent 能依查詢意圖動態選擇臺中路邊、路外或兩者工具，執行品質閘門、空間篩選、可解釋排序、retry/replan、human-in-the-loop 與結構化決策 Trace。

此版本是**目前狀態資訊 Agent**，不是預測 Agent：

- 路邊剩餘格是擷取當下的 `Observed`，不可當成抵達時可用量。
- 路外只顯示 API 原始燈號；精確剩餘位為 `Unknown`。
- 直線距離為 `Estimated`，不是步行路網距離。
- 費率、營業時間、來源更新時間及 source freshness 未提供時均為 `Unknown/UNVERIFIED`。
- 臺中 30／60 分鐘預測與滿位機率介面為 `DISABLED`；未載入新北模型。

## 實作架構

```text
Query
  → Intent Parsing
  → Dynamic Plan / Tool Registry
  → Roadside and/or Off-street Snapshot Tool
  → Schema + Capture-age + Source Quality Gate
  → Retry / Replan / Abstain
  → Coordinate Validation + Haversine Filter
  → Domain Ranking + Constraint Warnings
  → Observed Information Recommendations
  → Decision Trace / Human Review
```

| 元件 | 檔案 | 責任 |
|---|---|---|
| Orchestrator | `src/agent/taichung_mvp.py` | Intent、plan、tool selection、quality gate、retry/replan、HITL、cache、Trace |
| Snapshot connector | `src/connectors/taichung_snapshot.py` | 從 SQLite 讀取最新已保存官方 payload，不發網路請求 |
| Domain rules | `src/domain_rules/taichung_ranking.py` | Haversine 距離、資訊型候選排序與解釋 |
| CLI | `tools/run_taichung_agent.py` | 結構化 JSON／文字查詢與離線 snapshot replay |
| Trace generator | `tools/generate_phase3_traces.py` | 以真實已保存 snapshot 產生三種可重現案例 |
| Capture pilot | `tools/capture_taichung.py`、`tools/monitor_taichung.py` | one-shot 擷取、去重、持久化、失敗／品質紀錄 |

## 查詢與輸出契約

輸入支援：

- `destination.label/lat/lng`；未配置 geocoder，所以只有文字地名但沒有座標時轉 human review。
- `radius_km`、`parking_type=roadside|offstreet|any`。
- `max_budget`、`max_walk_km`、`top_k`。
- `require_known_fee=true` 時，未知費率候選會被排除；預設保留但明示未知，絕不假造費率。

輸出每個候選保留 payload SHA-256、raw path、observed time、source update time、品質旗標與排序分解。證據分類如下：

| 欄位 | 類別 |
|---|---|
| 路邊當下空格／占用／故障格 | Observed |
| 路外 `AvailableCarRGB` 原始燈號 | Observed |
| 直線距離 | Estimated |
| 費率、營業時間、路外精確空格、source freshness | Unknown／UNVERIFIED |
| 臺中未來空格與滿位機率 | Unknown；Prediction tool DISABLED |

## 可執行範例

目前時間執行會套用 30 分鐘 capture-age gate：

```powershell
python tools/run_taichung_agent.py --query-file examples/phase3_query_roadside.json
```

可重現既有 snapshot 的離線驗證；輸出會清楚標示 replay，不代表目前狀態：

```powershell
python tools/run_taichung_agent.py --replay-at-snapshot --query-file examples/phase3_query_roadside.json
python tools/generate_phase3_traces.py
```

擷取仍是 one-shot，沒有建立常駐服務：

```powershell
python tools/capture_taichung.py --source all --max-retries 2 --timeout 30
python tools/monitor_taichung.py
```

## 三種真實 Snapshot 決策 Trace

完整輸出在 `examples/phase3_traces.json`。

### 1. 路邊＋步行限制

- Query：API 樣本座標、路邊、半徑 0.6 km、最大步行限制 0.5 km。
- Planner 只選 `taichung_roadside_snapshot`。
- 品質閘門以限制通過：capture 有效，但 source timestamp/freshness 未驗證。
- 368 個路段候選中 14 個通過空間限制，回傳 3 個。
- 第一候選 `roadside:0434704`，直線距離估計 0.106549 km；3/24 是 snapshot 當下觀測，不是抵達時預測。

### 2. 路外＋預算

- Query：路外、1 km、預算 50。
- Planner 只選 `taichung_offstreet_snapshot`。
- 回傳 3 個附近設施；費率皆為 `Unknown`，`budget_constraint=UNKNOWN_NOT_VERIFIED`。
- `AvailableCarRGB` 只作 Observed raw color，`observed_available_spaces=null`，沒有轉成精確車位。

### 3. 多來源動態選擇

- Query：`parking_type=any`、5 km、步行上限 3 km。
- Planner 同時選路邊及路外工具，兩個來源各自通過品質閘門後合併排序。
- Trace 明確記錄兩次 tool selection/result、兩個 quality gate、domain filter 與最終 decision。
- Top-k 可能由路邊候選占據，這是排序結果，不代表路外工具未執行。

## 異常處理證據

| 情境 | 結果 |
|---|---|
| 缺少目的地座標 | `human_review_required`，要求補座標；不自行 geocode |
| API／tool timeout | 同工具有限 retry，失敗後 replan 至剩餘來源 |
| Snapshot 超過 30 分鐘 | quality gate 拒絕為 stale，不把舊狀態當目前狀態 |
| 無空間候選 | `no_candidates`＋HITL trace |
| 未知費率 | 預設保留並警示；strict known-fee 模式排除 |
| 路外燈號 | 保留原始 code，不產生數值剩餘位 |
| 重複查詢 | 同一 process 以 query hash 快取，不重複呼叫工具；Trace 記錄 cache reuse |
| 所有來源失敗 | abstain，`human_review_required` |

## 擷取試行控制

`config/taichung_capture_pilot.json` 定義建議 10 分鐘、下限 5 分鐘、每來源每小時最多 12 次、24 小時 pilot、timeout 30 秒與最多 2 次 retry。專案沒有建立或啟動排程；必須由使用者明確配置 Task Scheduler／cron。

現有手動測試已驗證 3 次／來源、SHA-256 去重、SQLite event、raw append-only、日誌與品質 alert。來源 timestamp、實際 cadence 與 freshness 仍為 UNVERIFIED。

## 測試摘要

- 全專案 34 項測試全部通過。
- Phase 3 新增 9 項 Agent 測試：動態選源、多來源、stale、retry/replan、未知費率、無候選、重複查詢、Trace 持久化及禁用預測。
- 三種案例使用真實已保存臺中 snapshot 產生，沒有假造 API 資料。

## 未解決限制

- 沒有 geocoder；目的地需提供已驗證座標。
- Haversine 不是實際步行路徑，Phase 4 前不能宣稱步行距離。
- API 沒有來源 timestamp、費率及營業時間；路外沒有數值剩餘位。
- 快照 coverage、更新 cadence 與 source freshness 尚未完成 24 小時 pilot。
- 臺中歷史未達 8 週，Ground Truth 與模型 Go/No-Go 未通過，預測保持停用。

## Phase 4 GIS 建議

1. 以 Leaflet 或 MapLibre 顯示目的地、搜尋半徑與候選 marker；marker 必須區分 Observed／Unknown。
2. 串接可信步行路網服務後，另存 `route_distance` 與來源；未取得前保留 Haversine `Estimated`。
3. 點擊 marker 顯示 observed time、capture age、source freshness、故障格、raw 燈號、未知費率及限制。
4. 顯示 Tool/Quality/Ranking Trace 摘要，讓使用者知道候選為何入選或被排除。
5. 啟用前先完成 24 小時 capture pilot；預測圖層要等 8 週歷史與 Ground Truth Go/No-Go PASS。
