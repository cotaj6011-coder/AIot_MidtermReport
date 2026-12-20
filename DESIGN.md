# ParkLens 期末設計與實作映射（V2 POC 修訂版）

更新日期：**2026-12-20**（固定資料截止 `2026-12-05 13:21` Asia/Taipei）。本版依 12/16 課堂反饋完成 V2 一鍵停車 AI Agent、極簡單題追問、遇滿保留條件改選、本機無個資隱性回饋與 PDCA / Heartbeat QC 雙層閉環重構，並清楚區分臺中 POC 服務與新北離線實驗。`proposal/`、`PHASE*_REPORT.md` 保留各階段歷史紀錄。

## 1. Problem and Contract

本專題明確定位為 **POC 概念驗證**（聚焦臺中核心熱點與公開開放資料），不越級宣稱 POS（服務驗證）或 POB（商轉驗證）。系統解決三大痛點：移動時間差（現在有位 ≠ 抵達時有位）、開放資料缺漏與幻覺風險，以及傳統停車 App 開頁攤開 10 欄位表單之高摩擦互動。

- **低摩擦 AI Agent 入口**：預設收合進階 10 欄位表單，改由「一鍵找附近車位」或簡短自然語言／語音啟動；未授權定位或語句缺地點時不亂猜預設座標，回傳 `status="clarification_required"` 並提供 4 顆熱點按鈕。
- **單題最小追問與有狀態改選**：硬性條件下查無候選時，在記憶體內試算單項最小放寬（如 `allow_offstreet` 或 `expand_radius`），僅拋 1 題單選確認；使用者點擊「這裡滿了，換下一個」時將首選加入 `excluded_entity_keys`，保留預算、車種與步行上限重算。
- **四級防幻覺證據標示**：區分 `Observed`（實測觀測）、`Estimated`（政策／幾何估計）、`Unknown`（未知與 `UNVERIFIED` 時間戳）及 `Experimental`（臺中 +30／+60 分鐘滿位風險機率）。
- **本機無個資隱性回饋**：監測導航採納、跳過改選、回報已滿與 60 秒內快速重查，排除系統自動預選，於瀏覽器 `localStorage` 匿名統計並微調排序偏好，絕不突破步行與預算硬性紅線。

臺中一般路邊車格研究模型狀態為 `EXPERIMENTAL`（`production_go = false`）。路外只保留觀測 RGB 燈號。新北 6,155 萬筆歷史實驗僅比較未來一桶／兩桶誤差，網站不載入新北權重。

## 2. Architecture（五大編號模組與雙層閉環）

```mermaid
flowchart LR
  U[① 一鍵／極簡互動前端<br/>React + Leaflet + 語音] --> API[② FastAPI & Agent 核心<br/>任務記憶 / 排除清單 / Trace]
  API --> T[③ 可抽換 Connector & 品質閘門<br/>POC 受控輪詢｜預留 Push/MQTT]
  S[SQLite WAL + raw payload<br/>SHA-256 去重] --> T
  T --> R[④ 風險校準與規則引擎<br/>portable_model.json + Valhalla]
  R --> U
  U -. 隱性行為事件 .-> FB[⑤ 隱性回饋與自進化閉環<br/>即時偏好權重 + PDCA/Heartbeat QC]
  FB -. 偏好權重 / 重訓觸發 .-> API
  FB -. 離線重訓 / 86 項測試守門 .-> R
  W[Windows 擷取與備份排程] --> S
  N[新北 6,155 萬筆歷史 ZIP] --> B[30m 分桶 / Purged 切分] --> V[五方法基準比較]
```

① 前端收合 10 欄位表單提供一鍵啟動與單題追問；② Agent 核心維護任務條件、`excluded_entity_keys` 與決策 Trace；③ 擷取層採可抽換 Connector 解耦（**POC 採限速受控輪詢保護政府 REST 來源，商轉預留訂閱制 Push / MQTT 推播介面**）；④ 規則與校準模型負責硬性過濾與風險排序；⑤ 雙層閉環兼顧即時偏好調權重與後台 PDCA / Heartbeat QC 漂移巡檢。新北分支僅作獨立離線基準。

### 五層級 AI Agent 架構映射（L1–L5）與一中街實例流向

| 層級 | ParkLens 對應元件與職責 | 一中街滿位改選實例（L1 → L5） |
|---|---|---|
| **L1 感知與 OpenData** | 臺中開放資料 `158166` / `83931` / `116052`、Valhalla OSM、可抽換 Connector（POC 受控輪詢／預留 Push） | 載入一中街周邊路邊剩餘格與路外 RGB 燈號快照（標註 `UNVERIFIED`） |
| **L2 工具與行動** | `roadside_snapshot`、`offstreet_snapshot`、`pedestrian_routes`、`taichung_prediction`（200 KB JSON） | Agent 調用快照工具與校準滿位風險推論，取得候選與步行距離 |
| **L3 記憶與狀態管理** | 任務條件記憶、`excluded_entity_keys`、SQLite WAL 去重、`localStorage` 匿名隱性回饋 | 首選遭回報滿位後將 `0544401` 寫入排除清單，保留預算與步行限制 |
| **L4 推理、規劃與決策** | 品質閘門、0 格過濾、單項最小放寬試算、Isotonic 風險＋偏好權重排序、PDCA 巡檢 | 排除 0 格與 `0544401` 後重算排序，選定 302m 外剩 9 格之 `0544402` |
| **L5 互動與多模態輸出** | 一鍵找附近車位、繁中語音、Generative UI 視圖、1 首選＋1 備選卡、單題追問與 8 步 Trace | 更新首選推薦卡、交代改推理由並記錄曝光（不誤計自動選中） |

## 3. Components and Implementation Mapping

| 元件 | 責任 | 實作位置 |
|---|---|---|
| 文字指令與動態圖表 | 辨識地標與條件、組裝摘要、流程、風險圖及比較表 | `src/agent/nl_parser.py` |
| 臺中 Agent | 規劃、動態選工具、品質決策、retry/replan、HITL、Trace | `src/agent/taichung_mvp.py` |
| Snapshot connector | 讀取 observation 與其 raw payload | `src/connectors/taichung_snapshot.py` |
| 臺中領域規則 | 預算篩選、距離與可用量評分 | `src/domain_rules/taichung_constraints.py`、`src/domain_rules/taichung_ranking.py` |
| 費率與路線 | 官方場站費率、路邊估計基準、Valhalla 步行路線 | `config/taichung_fee_catalog.json`、`src/services/pedestrian_routes.py` |
| 臺中研究模型 | 訓練、校準、JSON 推論、抵達觀測與 Top-k 評估 | `tools/train_taichung.py`、`src/services/taichung_prediction.py`、`tools/evaluate_taichung.py` |
| Capture | 官方 HTTP、重試、驗證與持久化 | `tools/capture_taichung.py` |
| Refresh coordinator | 新鮮度、single-flight、限流與 circuit breaker | `src/services/taichung_refresh.py` |
| SQLite contract | WAL、busy timeout、資料表與連線 | `src/storage/taichung_sqlite.py` |
| Monitoring / backup | 品質與運維摘要／一致性備份 | `tools/monitor_taichung.py`、`tools/backup_taichung_sqlite.py` |
| Web API | Health、quality、operations、query、Nominatim proxy | `web/backend/app.py` |
| GIS UI | 一鍵啟動、收合表單、地圖、1 首選＋1 備選決策卡、單題追問、語音與導覽 | `web/frontend/src/App.tsx`、`web/frontend/src/components/GenerativeAgentPanel.tsx`、`web/frontend/src/components/WalkMeThrough.tsx` |
| 隱性回饋與偏好引擎 | 本機 `localStorage` 匿名追蹤、排除自動選中、有效取捨統計與模擬展示 | `web/frontend/src/lib/implicitFeedback.ts`、`web/frontend/src/components/ImplicitFeedbackPanel.tsx` |
| V2 自動化驗收測試 | 一鍵、0 格排除、滿位重規劃、高鐵單題追問與隱性回饋權重測試 | `tests/test_agent_v2_upgrade.py`、`web/frontend/src/App.test.tsx` |
| 可重現交付建置腳本 | 18 頁 A–Z 簡報、論文／DIC3 報告、A3 向量海報與 08:09 影片 | `tools/build_az_presentation.py`、`tools/build_final_documents.py`、`tools/build_final_infographic.py`、`tools/build_final_video.py` |
| Windows operation | 路邊／路外／備份／網站四個工作 | `tools/task_scheduler/`、`tools/run_phase4_service.py` |
| 新北整合 | 清單、SHA-256、CRC、安全解壓與 manifest | `tools/integrate_new_taipei.py` |
| 新北實驗 | 分桶、特徵、分割、訓練與排除越界標籤後的抽樣重訓 | `tools/phase2_pipeline.py`、`tools/retrain_new_taipei.py` |
| 實驗稽核 | 邊界、變動子集、缺失與涵蓋率 | `tools/phase2_5_audit.py` |
| 離線推論 | Registry 雜湊核對後載入可信模型 | `predict.py` |
| Proposal 通用原型 | 早期 connector／baseline／orchestrator | `src/agent/orchestrator.py`、`src/prediction/baseline.py` |

## 4. Data Flow and Contracts

### 臺中 capture 與 observations

1. Capture 讀取 `config/taichung_sources.json` 的官方端點，驗證 HTTP、JSON、schema 與鍵。
2. `payloads` 以 `(source, sha256)` 去重內容；raw 不覆寫。
3. 每次成功擷取新增 `observations`，內容 SHA 相同也保留新的 `observed_at`；失敗另記 `capture_events`。
4. Connector 讀最新 observation，Agent 套用 capture-age 與品質閘門。
5. 回傳來源、observation 時間、payload SHA／raw path、品質與排序分解。

`observed_at` 是本系統擷取時間；`source_updated_at` 是來源更新時間，不可互換。目前來源更新時間無法驗證，source freshness 保持 `UNVERIFIED`。相鄰 SHA 改變只表示兩次觀測間曾變更，不能推定精確變更時刻。

路邊以 `(Section_ID, PS_ID)` 識別格位，再依路段聚合 status 0／1／2／unknown；unknown 不計空格。路外保留來源 ID 與 RGB 燈號，不由燈號推算精確剩餘位。

### 更新與重播

`CURRENT_DATA_CHECK` 依 [更新規則](config/taichung_refresh_policy.json) 檢查擷取時間，路邊上限 30 分鐘、路外 1,500 分鐘。過期可嘗試受限更新，失敗後仍須通過品質檢查。`OFFLINE_SNAPSHOT_REPLAY` 採快照時間並顯示歷史警語，不觸發官方停車資料更新。Render 預設使用固定快照。

Coordinator 控制 TTL、single-flight、來源最短間隔、每小時 attempt 限制、retry/backoff、timeout 與 circuit breaker；capture 模組仍單獨負責擷取與持久化。

### 新北歷史

ZIP → 363 個有效 JSONL → 保守路段複合鍵 → Asia/Taipei 30 分鐘分桶 → 完整網格 → 特徵／目標 → 時間分割 → 評估。路段鍵由正規化 ID＋名稱的 SHA-256 前 24 碼建立；缺少權威對照時不臆測合併多對多名稱。

桶內取最後有效觀測，無觀測桶標記 `missing_observation=true`，不補零。目標為**分桶時間鍵向後 1／2 桶**的 `AvailableSpaces`；代碼以 30／60 分鐘命名，要求目標桶存在。不是精確相對原始觀測時刻或使用者查詢時刻的即時 +30／+60 預測。

## 5. Domain Knowledge and Algorithm

瀏覽器支援時可用 Web Speech API 將繁體中文語音轉為文字。後端以規則辨識地標與條件；V2 啟用 `require_explicit_destination=True` 時，若查詢缺地點且無 GPS 座標，回傳 `status="clarification_required"` 與 4 顆臺中熱點按鈕，不再靜默預設臺中市政府。

Agent 依 `parking_type` 選路邊、路外或兩者；啟用 `require_available_now=True` 時自動過濾當下剩 0 格的路邊路段（保留具 RGB 燈號之路外設施）。工具失敗會有限重試與跨源降級；點選「這裡滿了，換下一個」則將首選加入 `excluded_entity_keys`，保留其餘條件重新排序。查無合格候選時，Agent 在記憶體內試算單項最小調整（`allow_offstreet` 或 `expand_radius`）並僅拋出一題單選追問。

超過預算的候選會排除，未知費率仍標示 Unknown，若設定 `require_known_fee=true` 也會排除。預設距離為 Haversine 直線估計。啟用 Valhalla 時最多查詢最近 20 個合格資源，以步行路線長度篩選與排序，未取得路線者排除。

排序偏好權重支援由隱性回饋推論之 `preference_bias`（僅在通過硬性過濾的候選池內微調，絕不突破步行／預算紅線）：`balanced` 預設為 `0.70 × 接近度 ＋ 0.30 × 可用比例`，`closer` 為 `0.85 / 0.15`，`more_spaces` 為 `0.50 / 0.50`；品質警示扣 `0.2`，取得研究預測時再扣校準滿位機率懲罰項。隱性回饋僅儲存於瀏覽器 `localStorage`（鍵值 `parklens_implicit_feedback_v1`，零座標／零原句／零 PII），排除系統自動預選 Rank #1，於最近 5 次中累積 ≥3 次有效取捨後自動切換。

| 類別 | 含義 |
|---|---|
| Observed | 已保存快照的路邊狀態、路外 RGB |
| Estimated | Haversine 直線距離、一般汽車路邊每小時 20 元及 08:00–20:00 的收費基準，實際收費依現場告示 |
| Unknown / UNVERIFIED | 未取得的費率、營業時間、來源更新時間、路外精確車位 |
| Predicted | 臺中一般路邊車格的抵達可用格數與滿位機率，須符合模型與觀測條件 |

## 6. AI Model and Experiments

### 臺中一般路邊車格

[訓練資料](final/evidence/taichung_training_report.json)截至 2026-12-05 17:06（臺北時間），涵蓋 361 個路段、1,227,836 筆有效觀測。依時間分 60% 訓練、10% 等張迴歸校準、10% 選模與選門檻、20% 測試，排除跨界標籤。標籤取預定抵達後 0–10 分鐘內第一筆有效觀測。兩個時距的格數預測皆選用 Persistence，滿位機率另由決策樹估計後校準。

後端從 `models/taichung/portable_model.json` 載入模型。Docker 建置時會從 `final/deployment/model/` 複製。缺檔時狀態為 `DISABLED`。預測另要求觀測不超過十分鐘、感測器無故障，且查詢時間晚於模型評估截止時間。提早重播時會回傳 `UNAVAILABLE_AS_OF`，避免引用未來資料。

### 新北原版 Phase 2 離線實驗

新北依 bucket time 建立當桶容量、lag、截至當桶的 rolling/history 與日曆週期等 17 個特徵。缺特徵的填補統計取自 train。桶內最後觀測不一定在桶起點已可取得，因此時間桶契約不等於已驗證所有真實 observed_at cutoff。Persistence、Historical Mean、Historical Median、RF、HGB 在相同 test rows 比較；RF／HGB 對 1／2 桶各有一個權重，共四個。

RF 為 8 棵樹、max_depth 14、min_samples_leaf 20、max_features 0.8；HGB 為 max_iter 250、learning_rate 0.08、max_leaf_nodes 31、l2_regularization 1.0；random_state 都為 42。版本由 `model_registry.json`、來源 inventory／manifest 與 `training_report.json` 追溯，不宣稱已有未建立的訓練環境鎖檔。

| Dataset / split | 數值 |
|---|---:|
| 原始有效列 | 61,550,068 |
| 規則網格／有效觀測桶 | 51,205,980／23,939,068 |
| 監督式樣本 | 43,384,609 |
| Train／validation／test | 25,072,871／9,132,803／9,178,935 |
| Train 名義截止 | 2026-06-01 01:30（Asia/Taipei） |
| Validation 名義截止 | 2026-07-31 06:30（Asia/Taipei） |

原版依全域 bucket time 的 60%／80% 時間點切分，未使用驗證集訓練或調參。上表列出清除越界標籤前的原始筆數。後續抽樣重訓另以驗證集選模，詳見第 8 節。

新北採 MAE、RMSE 評估。批次推論時間不含 Parquet I/O，不能代表網站端到端延遲。

## 7. Results

### 臺中抵達預測與推薦

| 指標 | +30 分鐘 | +60 分鐘 |
|---|---:|---:|
| 可用格數 MAE（格） | 1.169 | 1.586 |
| 滿位 PR-AUC | 0.799 | 0.750 |
| 滿位召回率 | 0.790 | 0.795 |
| Top-1 有位觀測率，僅按最近距離 | 84.34% | 85.77% |
| Top-1 有位觀測率，依當次觀測排序 | 93.54% | 91.87% |
| Top-1 有位觀測率，加入校準風險 | 96.28% | 95.73% |

[Top-k 比較](final/evidence/taichung_topk_comparison.json)涵蓋五個目的地共 1,140 次歷史查詢，每個時距 570 次。Top-1 有位觀測率只計入可判定的 511／492 次，另有 59／78 次無法判定。滿位召回率在兩個測試集皆低於 0.80。[消融實驗](final/evidence/taichung_agent_ablations.json)則比較五種來源狀況與四種處理策略，共 20 組。完整 Agent 未推薦過期資料，移除品質檢查的版本在路邊資料過期時出現誤推。

### 新北原版五方法比較

| 模型 | 整體 MAE | 整體 RMSE |
|---|---:|---:|
| Persistence | **0.326757** | 1.295137 |
| Random Forest | 0.402669 | **1.257068** |
| HistGradientBoosting | 0.537539 | 2.128264 |
| Historical Mean | 2.574218 | 6.863792 |
| Historical Median | 2.609080 | 8.614173 |

Persistence 整體 MAE 最佳；RF 整體 RMSE 較低不代表所有條件更好。30／60 分鐘零變化列占 85.35%／80.75%，有利於 Persistence；近滿位子集 Persistence MAE 仍較低。結果只適用可配對的新北離線樣本。

### 系統與 V2 互動驗證

2026-12-20 已通過 **75 項 Python `unittest`＋11 項前端 `Vitest`（合計 86 項全過）**、TypeScript 型別檢查與 Vite 正式建置。固定快照離線實測確認：一中街查詢自動跳過 0 格路段首推 `0544401`（6 格），回報滿位後排除並改推 `0544402`（9 格，302 m）；高鐵臺中站路邊無解時僅拋 1 題單選（改看路外／擴大至 1.5 km）；隱性回饋 3 次模擬偏多空位點擊後切換 `more_spaces` 並翻轉首選，且範圍外 1.5 km 滿位場仍 100% 排除。熱快照 p95 回應時間 0.255 秒。

[12/05 早期驗證](final/VALIDATION.md)的資料截止時間是 13:21（臺北時間）。當時路邊 3,389 次成功觀測中 3,381 次品質有效，路外 31 次皆有效。11/12 至 12/04 路邊有效擷取時段涵蓋率為 3,293／3,312＝99.4263%，僅涵蓋這段期間。當時的 8 個重播案例含拒絕情境，路外曾受共用 30 分鐘門檻影響，現行門檻已按來源分開。

[全新 Windows Python 3.11 環境驗證](final/deployment/FRESH_ENVIRONMENT_VALIDATION.md)僅涵蓋 12/05 舊版固定快照展示包。完整訓練環境重裝、本機 Docker 與後續版本不在該次驗證範圍。

## 8. Limitations and Credibility

- **新北時間邊界**　原版 4,966 筆訓練、5,047 筆驗證標籤越過名義截止，稽核未發現測試資料洩漏。[後續實驗](final/evidence/new_taipei_purged_training.json)排除越界標籤，每個時距抽取 50 萬筆訓練、10 萬筆驗證，重訓四個模型並在全部 9,178,935 筆測試列評估。兩個時距均選出 Persistence。現行完整訓練程式也已加入邊界判斷，尚未據此全量重訓。
- **Missingness**：Test 規則網格有效觀測率 54.26%，評估又要求未來桶有觀測，有 selection bias，不代表每個應預測時刻。
- **來源缺口**：202511 空月、202512 損壞、202608 缺失；複合鍵也可能將同一路段拆開。
- **外部有效性**　新北分桶結果無法直接推論臺中即時品質。臺中抵達後有位的觀測無法證明駕駛實際停入，五個目的地也無法代表全市。
- **臺中資料**　來源更新時間無法驗證，擷取時間只能表示本機讀取時點。路外精確空位仍未知，已配對費率與估算基準需分開呈現。
- **隱性回饋驗證範圍**：現階段已完成前端匿名事件追蹤、防自動預選偏差、權重動態調整與自動化模擬測試；尚未招募真實駕駛進行長期線上 A/B 實驗與反事實位置偏差校正，列為 Future Work。
- **運維**　四個 Windows 工作、正常觸發、備份與服務恢復有 11/12 歷史紀錄。睡眠、重開機及錯過排程後的補跑尚未完整驗證，無法據此保證實體斷電 SLA。

## 9. Contributions and Future Work

本專案將智慧停車從多欄位查詢 App 重構為「一鍵啟動、單題追問、遇滿保留條件改選、四級證據標示與隱性回饋雙層閉環」之 POC 領域 AI Agent，並建立臺中風險校準（96.28% +30m Top-1 / ECE < 0.006）與新北 6,155 萬筆基準之可重現跨城實證。

邁向 POS（服務驗證）與 POB（商轉驗證）之 Future Work 包含：累積跨季連續觀測重驗 Go/No-Go、透過可抽換 Connector 對接付費 Push / MQTT 即時推播、導入 PDCA 定期重訓流程，並執行真實駕駛線上隱性回饋 A/B 測試。

## 10. Run, Agent Know-How Encapsulation & Handover

安裝、初始化、測試與四支一鍵交付重建腳本見 [README.md](README.md)，交接與版本範圍見 [HANDOVER.md](final/HANDOVER.md) 和 [交付清單](final/SUBMISSION_CHECKLIST.md)。為確保原開發者不在時下一位工程師仍能接手，領域 know-how 已固化為：`README.md`、`DESIGN.md`、`models/taichung/portable_model.json`（200 KB）、`src/domain_rules/` 可讀規則契約、`tools/` 重現腳本與 86 項自動化測試。

截至 **2026-12-20**，本機已備妥全套 V2 交付物：18 頁匿名公開版 A–Z 簡報、3 頁英文會議論文、8 頁 DIC3 期末報告、A3 向量資訊圖表、**08:09 新版專題影片（`< 10 min`）**與更新開發摘要；待上傳新版 YouTube 連結並推播至 GitHub `main`（同步觸發 Render 部署）。含組員姓名之簡報保留於 gitignored `final/presentation/現場報告/`。
