# ParkLens 期末設計與實作映射

更新日期：2026-12-05。本文件描述已實作的「臺中資訊型 Agent／GIS＋新北分桶歷史預測比較」。`proposal/`、`PHASE*_REPORT.md` 保留歷史記錄。兩城市資料、語意與成果分開，不將新北模型當作臺中預測。

## 1. Problem and Contract

臺中流程接受目的地、查詢半徑、停車類型、預算、最大步行限制與 top-k，輸出附近已觀測資源、品質、距離估計、排序原因及 Trace。未知費率不能宣稱符合預算；Haversine 不能宣稱實際步行距離。失敗、過期或無合格候選時可 abstain／要求人工處理。

新北流程離線比較未來一桶／兩桶剩餘位的預測誤差。臺中 30／60 分鐘預測與滿位機率介面保持 `DISABLED`；網站不載入新北模型。

學期交付依既有資料於 12/16 前完成；原先八週連續歷史、coverage ≥90% 與模型改善門檻屬生產預測驗收，未通過且不是此次資訊型 Demo／歷史比較的先決條件。

## 2. Architecture

```mermaid
flowchart LR
  U[React / Leaflet GIS] --> API[FastAPI]
  API --> A[臺中資訊型 Agent]
  A --> T[路邊 / 路外工具選擇]
  T --> S[SQLite observations + raw payload]
  T --> Q[品質閘門 / retry / replan]
  Q --> R[空間篩選 / 可解釋排序]
  R --> E[候選 / 證據 / HITL]
  E --> U
  API --> F[受限更新 Coordinator]
  F --> C[One-shot 官方 API capture]
  C --> S
  W[Windows capture / backup tasks] --> S
  N[新北歷史 ZIP / JSONL] --> B[30 分鐘分桶 / 缺值網格]
  B --> X[時間特徵與分割]
  X --> M[Persistence / Mean / Median / RF / HGB]
  M --> V[共同 test 比較與可信度稽核]
```

兩條流程無模型部署連線。FastAPI 同源提供前端與 API；本機啟動固定綁定 `127.0.0.1:8000`。

## 3. Components and Implementation Mapping

| 元件 | 責任 | 實作位置 |
|---|---|---|
| 臺中 Agent | Intent、規劃、動態選工具、品質決策、retry/replan、HITL、Trace | `src/agent/taichung_mvp.py` |
| Snapshot connector | 讀取 observation 與其 raw payload | `src/connectors/taichung_snapshot.py` |
| 臺中 domain rules | Haversine 篩選與資訊型排序 | `src/domain_rules/taichung_ranking.py` |
| Capture | 官方 HTTP、重試、驗證與持久化 | `tools/capture_taichung.py` |
| Refresh coordinator | 新鮮度、single-flight、限流與 circuit breaker | `src/services/taichung_refresh.py` |
| SQLite contract | WAL、busy timeout、資料表與連線 | `src/storage/taichung_sqlite.py` |
| Monitoring / backup | 品質與運維摘要／一致性備份 | `tools/monitor_taichung.py`、`tools/backup_taichung_sqlite.py` |
| Web API | Health、quality、operations、query、Nominatim proxy | `web/backend/app.py` |
| GIS UI | 地圖、表單、候選、狀態與 Trace | `web/frontend/src/App.tsx` |
| Windows operation | 路邊／路外／備份／網站四個工作 | `tools/task_scheduler/`、`tools/run_phase4_service.py` |
| 新北整合 | 清單、SHA-256、CRC、安全解壓與 manifest | `tools/integrate_new_taipei.py` |
| 新北實驗 | 分桶、特徵、分割、訓練與同樣本評估 | `tools/phase2_pipeline.py` |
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

`CURRENT_DATA_CHECK` 依目前時間套用 30 分鐘 capture-age gate；有效快照不擷取，過期時可經受限更新再查詢。`OFFLINE_SNAPSHOT_REPLAY` 使用既有快照時間，不觸發更新並顯示歷史警語。失敗更新不能繞過 stale gate。

Coordinator 控制 TTL、single-flight、來源最短間隔、每小時 attempt 限制、retry/backoff、timeout 與 circuit breaker；capture 模組仍單獨負責擷取與持久化。

### 新北歷史

ZIP → 363 個有效 JSONL → 保守路段複合鍵 → Asia/Taipei 30 分鐘分桶 → 完整網格 → 特徵／目標 → 時間分割 → 評估。路段鍵由正規化 ID＋名稱的 SHA-256 前 24 碼建立；缺少權威對照時不臆測合併多對多名稱。

桶內取最後有效觀測，無觀測桶標記 `missing_observation=true`，不補零。目標為**分桶時間鍵向後 1／2 桶**的 `AvailableSpaces`；代碼以 30／60 分鐘命名，要求目標桶存在。不是精確相對原始觀測時刻或使用者查詢時刻的即時 +30／+60 預測。

## 5. Domain Knowledge and Algorithm

Agent 依 `parking_type` 選路邊、路外或兩者；工具失敗先有限 retry，再 replan 其他來源。資料過期、全部失敗或無候選時可 abstain／HITL。缺目的地座標的 CLI 查詢要求補充；網站可透過 Nominatim 搜尋取得座標。

排序依距離、路邊觀測可用比例與品質懲罰等既有規則。Haversine 是直線估計；未知費率明示 Unknown，`require_known_fee=true` 時排除。路外燈號不轉數值空格。Trace 保存工具、品質、篩選、排序與人工處理原因。

| 類別 | 含義 |
|---|---|
| Observed | 已保存快照的路邊狀態、路外 RGB |
| Estimated | Haversine 直線距離 |
| Unknown / UNVERIFIED | 未提供的費率、營業時間、來源時間、路外精確車位 |
| Predicted | 臺中介面停用，不產生未來車位或滿位機率 |

## 6. AI Model and Experiments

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

切分依全域 bucket time 的 60%／80% 時間位置。**保留的 validation split 未用於訓練或調參**；現有 `train()` 讀取 train 與 test，不能描述為已做 validation 選模或超參數搜尋。

指標為 MAE、RMSE；批次推論時間不含 Parquet I/O，不能當成網站端到端延遲。未完成臺中滿位風險校準、抵達 Ground Truth、Top-k 成功率或線上 SLA 驗證。

## 7. Results

| 模型 | 整體 MAE | 整體 RMSE |
|---|---:|---:|
| Persistence | **0.326757** | 1.295137 |
| Random Forest | 0.402669 | **1.257068** |
| HistGradientBoosting | 0.537539 | 2.128264 |
| Historical Mean | 2.574218 | 6.863792 |
| Historical Median | 2.609080 | 8.614173 |

Persistence 整體 MAE 最佳；RF 整體 RMSE 較低不代表所有條件更好。30／60 分鐘零變化列占 85.35%／80.75%，有利於 Persistence；近滿位子集 Persistence MAE 仍較低。結果只適用可配對的新北離線樣本。

臺中 Agent、GIS、受限更新、觀測保存、備份與 Windows 工作已實作。2026-12-05 當次重驗為 **53／53 Python tests、2／2 前端 tests、production build 通過，8 個固定快照 replay 情境符合預期**。本機 health 為 HTTP 200、database `ok`、prediction `DISABLED`，證據見 [final/VALIDATION.md](final/VALIDATION.md)。

固定資料截止為 2026-12-05 13:21（Asia/Taipei）；路邊 3,389 次成功觀測中 3,381 次品質有效，路外 31 次皆有效。11/12-12/04 路邊品質有效擷取時段覆蓋率為 3,293／3,312＝99.4263%，不是路段完整率、source freshness 或 SLA。

Replay 包含明確拒絕：路外每日快照被共用 30 分鐘 stale 門檻排除，單獨查詢無候選；嚴格已知費率、極小範圍與過期快照也可無候選。這些是已確認行為與限制，不改寫成所有查詢成功推薦。

Source ZIP 已通過乾淨解壓服務驗證，另於**全新、隔離的 Windows Python 3.11.9 venv** 從 PyPI 安裝固定展示 runtime；安裝與 `pip check` 通過，health／首頁／JS 為 HTTP 200，路邊 replay 有 5 個候選、prediction 保持 `DISABLED`。查詢前後 observation／payload／capture event 均為兩筆，刷新沒有網路請求；33 個 runtime 檔案雜湊與實測包一致。證據見 [fresh_environment_validation.json](final/deployment/fresh_environment_validation.json) 與 [說明](final/deployment/FRESH_ENVIRONMENT_VALIDATION.md)。此結果只涵蓋展示 runtime，不代表全量訓練依賴重裝、重訓或本機 Docker engine 已測；Render 平台的 Docker 建置與部署已另行驗證。

## 8. Limitations and Credibility

- **Split 邊界**：4,966 筆 train label、5,047 筆 validation label 越過名義截止。稽核指出 train label 仍早於 test 約兩個月，未發現 test leakage；但未 purge／重訓，不宣稱已修復。
- **Missingness**：Test 規則網格有效觀測率 54.26%，評估又要求未來桶有觀測，有 selection bias，不代表每個應預測時刻。
- **來源缺口**：202511 空月、202512 損壞、202608 缺失；複合鍵也可能將同一路段拆開。
- **外部有效性**：新北不是臺中，分桶離線結果不是任意時刻即時品質；未做跨城市遷移或 arrival ground truth 驗證。
- **臺中資訊**：來源時間無法驗證，路外精確空位、費率與營業時間等未知；新 observation 不保證來源內容剛更新。
- **運維**：2026-11-12 四個工作、正常觸發、備份與服務停止／恢復已有實證；真正睡眠、重開機與 missed-start recovery 未完整實證。Interactive principal 登出後不保證運作。本次本機服務 health 已重驗；四個排程完整現況與公開可訪問性仍另列驗證。

新北比較維持 **CONDITIONALLY TRUSTWORTHY**；生產預測 **NOT READY**；臺中 prediction **DISABLED**。

## 9. Contributions and Future Work

本次貢獻為可追溯的資訊型 Agent／GIS、分離內容與觀測的保存機制、可執行本地運維，以及揭露 baseline 優勢與資料偏差的新北歷史比較。這些成果作為本次學期交付，不等待八週。

未來工作包含 purged split 重驗、降低缺失偏差、可信來源時間與步行路網、臺中 Ground Truth 與生產門檻評估；這些不是已完成成果。

## 10. Run and Handover

安裝、初始化、網站與測試見 [README.md](README.md)；source／data／run／test 見 [final/HANDOVER.md](final/HANDOVER.md)，[口試稿](final/ORAL_DEFENSE.md) 提供十題與三分鐘 Demo。4 頁論文、10 頁 DIC3、24 頁 PPT、A3 資訊圖表及對話紀錄已完成。影片 **19:01.223**，含 24 頁簡報＋4 段真實 Demo；全片 11,412 影格解碼、287 段字幕與 28 段抽幀檢查通過。字幕為逐句近似時間、Trace 僅部分可視，未全片人工聽審；詳見 [影片驗證](final/video/VIDEO_VALIDATION.md)。

四個模型與實驗產物的獨立 ZIP 已通過 registry、全部成員與內外 manifest／checksum 核對；不含全量重訓資料，見 [實驗交接](final/EXPERIMENT_HANDOVER.md)。新增成果集中 `final/`，完整狀態見 [交付清單](final/SUBMISSION_CHECKLIST.md)。

**首批期末成果已推送至公開 GitHub `main` 並驗證（`6cc065e`）**；公開內容採 Source manifest 白名單，不含模型、完整 raw、logs 或影片。**[Render 免費 Web Service](https://parklens-final-demo.onrender.com/)** 已以 Docker 部署於新加坡，版本 `5f92cd7`；[公開 HTTP／replay 驗證](final/deployment/render_public_validation.json) 通過，prediction 仍為 `DISABLED`，外部刷新回應 403。UI／API 的 `bind_policy=localhost-only` 是既有硬編碼文字，不代表公開查詢服務只限本機。後續狀態見 [PUBLICATION_STATUS](final/PUBLICATION_STATUS.md)。
