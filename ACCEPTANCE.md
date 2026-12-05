# 最終驗收

驗收日期：2026-11-08

## iLearning 六項評分

| 項目 | 配分 | 得分 | 證據 |
|---|---:|---:|---|
| Introduction：動機、背景、問題、限制、創新、貢獻 | 20 | 20 | 抵達時間問題、兩類 gap、H1–H3、Agent 必要性與範圍完整 |
| Related Work：AI、Domain、Article Summary | 20 | 19 | 8 篇研究、1 資料集與官方來源；[8][11][13] 已校正；臺中長期實證仍未完成 |
| Deep Research：5 Mindsets、3 Controversies、10 Questions | 20 | 20 | Proposal 第 3 節；PPT pp.5–7 |
| Proposed AI Agent and Architecture | 20 | 19 | planning、tool selection、retry/replan、human、post-verify 與可執行原型；尚非正式線上部署 |
| Flowchart、Pseudocode、Technical Feasibility | 15 | 14 | 三者一致；C1 測試、完整評估與 Go/No-Go；臺中模型成效仍 Unverified |
| Git Repository and DESIGN.md | 5 | 5 | 真實 Git repo、可執行原型、34 tests、完整 DESIGN |
| **總分** | **100** | **97** | **達到內部 95 分品質目標** |

此分數評估 Proposal 品質，不代表 H1–H3 或臺中模型效果已獲實驗支持。

## 必要驗收

- [x] C1、M1–M8、m1–m5 均有修復證據。
- [x] Pseudocode 每個候選使用自身 `o.quality` 並有回歸測試。
- [x] Architecture／Flowchart／Pseudocode 邏輯一致。
- [x] PPT 含 10 Questions、三項爭議證據且共 16 頁。
- [x] 路邊複合主鍵、狀態聚合與歷史擷取規則完整。
- [x] UCI 品質報告可重現。
- [x] 預測與推薦驗證方案完整。
- [x] Git repository 與最小可執行原型存在。
- [x] [8]、[11]、[13] 已修正。
- [x] Proposal、DOCX、PPTX、README、DESIGN 與資料文件已同步。
- [x] DOCX 11 頁與 PPTX 16 頁皆已逐頁渲染檢查。
- [x] Proposal／期末實作狀態明確區分。
- [x] 新北 Phase 2 全量 61,550,068 筆完成串流建置，沒有把小樣本結果冒充全量。
- [x] 30／60 分鐘 Persistence、歷史平均／中位數、Random Forest、HistGradientBoosting 使用共同時間測試集。
- [x] 測試集 9,178,935 筆；Persistence MAE 0.326757 最佳，ML 未優於 Baseline並已如實標示。
- [x] 四個本地模型權重具 SHA-256 registry；`predict.py` 只載入驗證相符的 Phase 2 產物。
- [x] 舊 `model.joblib` 維持 UNVERIFIED 且未反序列化。
- [x] Phase 2.5 確認 0 筆非未來 target、0 筆錯誤 horizon、0 筆重複 sample key；切分邊界越界與 missingness bias 已揭露。
- [x] 零變化、變動幅度、誤差分位、近滿位、路段樣本不均與時間斷層均有分層稽核。
- [x] 臺中兩個官方 API 各完成三次真實擷取；唯一鍵、去重、raw、SQLite、日誌及警示紀錄已驗證。
- [x] 臺中 collector 判定 READY FOR SCHEDULED PILOT；cadence、來源時間與 training data 維持 UNVERIFIED／NOT READY。
- [x] Phase 3 Agent 依 intent 動態選擇路邊、路外或多來源工具，非固定 pipeline。
- [x] Quality gate、有限 retry/replan、HITL、重複 query cache 與可持久化 Trace 均有測試。
- [x] Observed／Estimated／Unknown 嚴格區分；臺中 prediction interface 為 DISABLED。
- [x] 三種真實 snapshot Trace 與異常案例完成，沒有假造費率、營業時間或路外精確空格。
- [x] Capture pilot 有頻率、timeout、retry 與 request 上限；未啟動背景排程。

## 繳交檢查清單

- [x] `proposal/智慧停車AI_Agent_Proposal.docx`
- [x] `proposal/智慧停車AI_Agent_Proposal.pptx`
- [x] `proposal/proposal.md`
- [x] `README.md`、`DESIGN.md`
- [x] `REVIEW_RESOLUTION.md`、`ACCEPTANCE.md`、`PROGRESS.md`
- [x] `src/`、`tests/`、`tools/analyze_uci.py`
- [x] `data/uci_quality_report.json`
- [x] `PHASE2_REPORT.md`、`predict.py`、`tools/phase2_pipeline.py`
- [x] 無遠端 push 或未授權外部變更

## 剩餘風險

臺中至少 8 週歷史、臺中 H1–H3、線上 SLA、更新頻率、GIS Demo 與臺中模型效果屬期末 Planned／Unverified，不得把新北 Phase 2 結果宣稱為臺中成效。新北缺月、損壞月與多對多路段識別仍是已揭露限制。

## Phase 4 驗收

| 項目 | 狀態 | 證據 |
|---|---|---|
| FastAPI 沿用 Phase 3 Agent | PASS | `web/backend/app.py`、API tests |
| React/TS/Leaflet 與 OSM GIS | PASS | production build、桌面截圖 |
| 動態路邊／路外工具選擇 | PASS | Phase 3 registry 與 trace |
| 查詢條件與推薦理由／Trace | PASS | dashboard、`examples/phase4_api_traces.json` |
| Observed/Estimated/Predicted/Unknown | PASS | UI badges、prediction `DISABLED` |
| 路外燈號不轉精確空位 | PASS | popup/card 顯示原始 RGB |
| 品質監控與 stale 拒絕 | PASS | `/api/quality`、`test_current_query_rejects_stale_snapshots` |
| API down／無候選／unknown fee／replan | PASS | Phase 3 + Phase 4 tests |
| RWD 與 browser console | PASS | 390px screenshots；0 error / 0 warning |
| 臺中預測 | NOT ENABLED | 歷史資料與 Ground Truth 尚未通過 Go/No-Go |

詳細命令、限制與 Phase 5 建議見 `PHASE4_REPORT.md`。
## Phase 4.5 驗收

| 條件 | 狀態 | 證據 |
|---|---|---|
| 過期快照受限自動更新 | PASS | Refresh coordinator + stale refresh test |
| API 失敗不回傳假即時資料 | PASS | failure/circuit tests；Agent stale gate |
| 相同內容仍保留觀測時間 | PASS | `observations`；offstreet Pilot 4 observations/1 SHA |
| TTL／Single-flight／Rate Limit | PASS | concurrency/rate tests |
| Retry/Backoff／Timeout／Circuit Breaker | PASS | capture + coordinator tests |
| captured/source/content change 分離 | PASS | SQLite schema、API/UI labels |
| 前端資料狀態與手動更新 | PASS | production build、browser QA |
| Windows 排程與失敗恢復 | PASS（未啟用） | `tools/task_scheduler/` scripts |
| 真實短 Pilot | PASS | 兩來源 HTTP 200、quality valid |
| 臺中預測 | DISABLED | `/api/health` 與 Agent contract |

完整結果與限制見 `PHASE4_5_REPORT.md`。
## Phase 4.6 驗收

| 項目 | 狀態 | 證據 |
|---|---|---|
| Windows 原生部署決策 | PASS | `PHASE4_6_REPORT.md`；IIS 評估 |
| 擷取與網站服務獨立 | PASS | 四個 Task Scheduler actions |
| 開機恢復／重複防護／逾時 | PASS | AtStartup/AtLogOn、StartWhenAvailable、IgnoreNew、atomic lock；正式工作已安裝啟用 |
| Observation 時間語意 | PASS | 11 roadside、6 offstreet observations；缺口未回填 |
| SQLite WAL／索引／備份 | PASS | automated restore/integrity test + real backup |
| 漏抓／失敗／容量／health 監控 | PASS | `/api/operations/status` + dashboard |
| localhost／CORS／管理保護 | PASS | security tests；remote client 403 |
| 正常、API down、duplicate、restart Pilot | PASS | tests + runtime evidence |
| 一鍵安裝／啟停／狀態／移除 | PASS | 四個工作已安裝；3 Ready、1 Running |
| Task Scheduler／IIS／外網 | ACTIVE／NOT ENABLED／NOT ENABLED | 原生排程已啟用；未安裝 IIS、未開放外網 |
| 臺中預測 | DISABLED | health contract |

完整限制與正式運作建議見 `PHASE4_6_REPORT.md`。

## Phase 4.6 正式啟用重新驗收（2026-11-12）

| 驗收標準 | 實際結果 |
|---|---|
| 四個排程存在且 Enabled | PASS：3 Ready、1 Running，全部 Enabled |
| 擷取工作實際新增 observation | PASS：roadside 增至 10、offstreet 增至 6，LastResult 0 |
| Roadside 正常觸發 | PASS：00:06 自動執行，observation 9 → 10，NextRun 00:16 |
| FastAPI 不依賴終端機運作 | PASS：Task Scheduler 直接管理 Python；停止後 health down、啟動後新 PID 恢復 ok |
| 備份工作可正常執行 | PASS：23:53 手動執行 LastResult 0、integrity ok |
| 觸發器與恢復 | PARTIAL：正常觸發、Boot／Logon、IgnoreNew 已驗證；StartWhenAvailable=true 已套用但未完成真正睡眠／服務中斷補跑實證 |
| localhost／無外網 | PASS：僅監聽 127.0.0.1:8000 |
| 睡眠與電池 | PASS（依本機條件）：無電池桌機；定時工作 WakeToRun=true，服務由 Boot／Logon 恢復；保留電池安全預設 |
| 缺口揭露 | PASS：02:22–23:52 約 21.5 小時 Roadside 缺口已記錄，未偽造或回填 |

目前總狀態：**PARTIAL**。Task Scheduler Operational event log 為 Disabled；StartWhenAvailable 的實際補跑仍缺少允許睡眠、重開機或停止 Task Scheduler 服務的維護時段證據。
