# Phase 4 臺中智慧停車 GIS 與 Agent 整合報告

## 結論

Phase 4 MVP 已完成：FastAPI 直接沿用 Phase 3 `TaichungInformationAgent`，React/TypeScript/Leaflet 提供 OSM 地圖、條件查詢、候選清單、地圖聯動、品質狀態與決策 Trace。臺中預測維持 `DISABLED`，未載入或轉移新北模型。

## 本機 Demo

```powershell
powershell -ExecutionPolicy Bypass -File tools/build_phase4_frontend.ps1
powershell -ExecutionPolicy Bypass -File tools/start_phase4_demo.ps1
```

開啟 <http://127.0.0.1:8000>。服務為前景程序，`Ctrl+C` 即停止；不建立排程或常駐服務。

## 架構

```text
React/Leaflet ──POST /api/agent/query──> FastAPI ──> Phase 3 Orchestrator
      │                                      │              │
      ├─ OSM tiles                           ├─ quality API  ├─ dynamic tool selection
      └─ Nominatim search proxy              └─ SQLite       └─ roadside/offstreet snapshots
```

- API：`web/backend/app.py`
- 前端：`web/frontend/src/App.tsx`
- 正式靜態輸出：`web/frontend/dist/`（建置產物，不納入 Git）
- 決策日誌：`logs/phase4_agent_decisions.jsonl`（不納入 Git）

## 證據語意

| 類別 | 網站用途 |
|---|---|
| Observed | 路邊快照車格狀態、路外原始 RGB 燈號 |
| Estimated | Haversine 直線距離；不是步行路線 |
| Predicted | 停用；不顯示臺中 30/60 分鐘車位或滿位機率 |
| Unknown | 費率、營業時間、來源更新時間、路外精確剩餘位 |

離線重播模式固定顯示警語；快照狀態不得解讀為抵達時可用車位。頁面載入時間未被當成來源更新時間。

## 三種可重現決策情境

執行 `python tools/generate_phase4_evidence.py`，證據輸出於 `examples/phase4_api_traces.json`。

| 情境 | 工具選擇與結果 |
|---|---|
| 離線重播、路邊＋路外 | Planner 選兩個 snapshot tools；品質閘門以擷取當下重播通過，回傳候選並顯示歷史警語 |
| 目前資料檢查 | 兩來源皆因 `capture_stale` 拒絕；結果 `no_candidates`，未以舊資料冒充即時資料 |
| 已知費率必要 | 費率為 Unknown，domain rule 排除全部候選；結果 `no_candidates` |

API 失敗與重新規劃由 `test_failure_retries_and_replans` 驗證；OSM API 失敗由 `test_geocode_api_failure_is_explicit` 驗證並回傳 502。

## 測試證據

| 驗證 | 結果 |
|---|---|
| Python 全量 unittest | PASS，42 tests |
| Frontend Vitest | PASS，1 test |
| TypeScript + Vite production build | PASS，74 modules |
| 桌面瀏覽器查詢與地圖／清單聯動 | PASS |
| 390px 手機地圖／清單切換 | PASS |
| 修正後 browser console | PASS，0 error / 0 warning |

截圖：`docs/screenshots/phase4-dashboard.png`、`phase4-mobile.png`、`phase4-mobile-list.png`。

## 品質監控與擷取試行

`GET /api/quality` 讀取 SQLite/monitor 統計，顯示筆數、最後擷取、capture age、重複事件、失敗事件、來源時間可用性。既有政策維持最短 5 分鐘、建議 10 分鐘、每來源每小時最多 12 次、SHA-256 去重、SQLite/JSONL 失敗紀錄。此次未執行新擷取，未建立排程。

## 限制

- 目前持久化快照已過 30 分鐘，因此「目前資料」模式正確拒絕；展示候選需明確使用離線重播。
- 來源未提供可驗證更新時間，source freshness 為 `UNVERIFIED`。
- OSM Nominatim 與地圖圖磚需網路；地理編碼失敗不影響已知座標查詢。
- 路外 RGB 只呈現原始狀態，不轉成精確剩餘位。
- 距離是 Haversine，不是實際步行距離。

## Phase 5 建議

優先加入經授權的步行路網距離、公開費率／營業時間資料合約與無障礙資訊；完成至少 8 週臺中歷史資料、Ground Truth、來源時間與 Go/No-Go 驗證後，才評估啟用臺中預測工具。
