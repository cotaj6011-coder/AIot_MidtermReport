# 期末證據與驗證紀錄

資料統一截止：**2026-12-05 13:21:00（Asia/Taipei）**。測試與圖表產出於同日；生成時間不等於資料更新時間。

## 本次驗證

| 項目 | 結果 | 證據 |
|---|---|---|
| 既有 Python 測試 | **53／53 通過**；0 failure、0 error、0 skipped | `evidence/python_tests.json`、`python_tests.log` |
| 既有前端測試 | **2／2 通過** | `evidence/frontend_tests.log` |
| TypeScript＋Vite production build | **通過**；74 modules | `evidence/frontend_build.log` |
| 本機 `/api/health` | HTTP 200；database `ok`；prediction `DISABLED` | `evidence/local_service_health.json` |
| 固定快照 API replay | 8 個情境符合記錄的預期行為 | `evidence/replay_summary.csv`、`replay_results.json` |

Python 測試使用原測試集，僅以執行期 guard 對正式 capture SQLite 強制 `mode=ro`，並把 API 決策 log 導向 `final/evidence`；暫存測試資料庫與測試邏輯保持原行為。前端執行 `npm test`、`npm run build`。本次沒有抓取外部資料、啟動新排程或重新訓練模型。

## 臺中固定查核快照

| 指標 | 路邊 | 路外 |
|---|---:|---:|
| 擷取嘗試 | 3,400 | 31 |
| 成功回應／持久化觀測 | 3,389 | 31 |
| 品質檢查有效觀測 | 3,381 | 31 |
| 品質檢查無效觀測 | 8 | 0 |
| 不同 payload | 3,338 | 2 |
| 有效 record-time 筆數 | 34,384,944 | 44,010 |
| 不同 payload 原始 bytes | 5,190,553,700 | 746,683 |
| 最新單次資料筆數 | 10,186 | 1,436 |
| 最後成功擷取（台灣時間） | 12/05 13:16:20 | 12/05 03:15:01 |

來源：`evidence/summary.json`。SQLite 在單一只讀 transaction 中讀取後，以固定截止時間篩選；`quick_check=ok`，此截止範圍內引用的 raw 檔皆存在。

`record-time` 是各次觀測所含資料列的加總，**不是不同停車格數**。相同 JSON payload 的重複觀測仍會累積 observation；不得把 observations、payloads 與 record-time 混為一種數量。8 次路邊無效回應各含 1 筆缺必要欄位的資料，已排除於有效 record-time。

選定完整日窗口 **11/12–12/04**：路邊每 10 分鐘至少一筆觀測的時段數為 **3,300／3,312＝99.6377%**；若要求品質檢查通過，則為 **3,293／3,312＝99.4263%**。路外為 **23／23 日**。這是擷取時段覆蓋率，**不是路段完整率、來源 freshness 或正式 SLA**。`daily_capture_coverage.csv` 保留 11/10 起所有日期，並標示首日與截止日，不隱藏早期低覆蓋率。

兩來源均沒有來源更新 timestamp，因此 source freshness 仍為 `UNVERIFIED`；擷取成功或 payload 改變不能替代此證據。路外顏色訊號不當作精確剩餘位數。

## 新北既有實驗證據

原始有效 JSONL **61,550,068** 筆，30 分鐘有效觀測桶 **23,939,068**，衍生監督式樣本 **43,384,609**，共同測試集 **9,178,935**。這些是同一資料的不同表示，不能相加。原始時間涵蓋 2025/05/02～2026/11/02，但有缺月、缺日。

| 模型 | 整體 MAE | 整體 RMSE |
|---|---:|---:|
| Persistence | **0.326757** | 1.295137 |
| Random Forest | 0.402669 | **1.257068** |
| HistGradientBoosting | 0.537539 | 2.128264 |
| Historical Mean | 2.574218 | 6.863792 |
| Historical Median | 2.609080 | 8.614173 |

來源：`new_taipei_metrics.csv`、`new_taipei_stratified_metrics.csv`、`summary.json`。本次匯出既有 training/audit 結果，未把它描述為新訓練或重跑性能實驗。

必須隨結果揭露：

- Persistence 的整體 MAE 最佳；RF 僅在 RMSE 較低，不能宣稱 ML 全面優於 baseline。
- 測試期規則網格觀測率 **54.26%**；指標又要求有精確未來桶觀測，因此只代表可配對樣本。30／60 分鐘零變化樣本占 **85.35%／80.75%**。
- **4,966** 筆 train label 與 **5,047** 筆 validation label 越過名義分割邊界。保留的 validation 未用於 fit／調參，train labels 沒有到達 test 時期；這不等於已採用 purged split。
- 時間先向下取整、桶內保留最後觀測，因此報告使用「後 1／2 個 30 分鐘桶」語意；尚未驗證以真實 `observed_at` 為 cutoff 的精確即時 +30／+60 分鐘預測。
- 新北離線結果不能外推為臺中預測改善、抵達時有位或真實 Top-k Success。

## 固定快照 replay

使用截止時間之前的兩份最新已存 snapshot，核對原始檔 SHA-256 後，經 FastAPI TestClient → 原 Agent → 原領域規則執行。connector 以凍結 snapshot 替換；禁止 refresh；完整 request、response、trace、快照 hash 與單次耗時在 `replay_results.json`。

| 情境 | 結果 |
|---|---|
| 路邊座標查詢 | `ok`，5 個候選 |
| 多來源查詢 | `ok`，5 個候選；路外來源被 stale gate 排除 |
| 路外單獨查詢 | `no_candidates`；共用 30 分鐘 stale 門檻拒絕每日擷取的舊快照 |
| 預算已給但費率未知 | 保留候選並標 `Unknown`，不捏造價格 |
| 嚴格要求已知費率 | `no_candidates` |
| 極小範圍 | `no_candidates` |
| 無效半徑 | HTTP 422 |
| 模擬快照時間超過 31 分鐘 | `no_candidates`，trace 明列 `capture_stale` |

「符合預期」包含明確拒絕或無候選，**不是所有功能都成功推薦**。路外每日擷取與共用 stale 門檻的既有不一致只記錄，未擴大修改。本次沒有用真實停車結果評估推薦。單次耗時不含網路、SQLite 與 raw 檔讀取，不是 p95 或線上 SLA。

## 圖表與重現

- `evidence/figures/model_mae.png`／`.svg`：共同測試集、30／60 分鐘桶 MAE。
- `evidence/figures/capture_coverage.png`／`.svg`：全部日期的臺中路邊擷取時段覆蓋率。
- `evidence/figures/observation_coverage.png`／`.svg`：新北測試期有效／缺失網格。
- 三組圖已檢視，標籤完整無裁切；論文可用 SVG，簡報可用 PNG 或原生圖表。
- `evidence/provenance.json` 保存報告、政策與關鍵程式碼的 SHA-256；政策頁資訊是既有紀錄，未冒充本次重新查網路。

```powershell
python tools/final_evidence.py snapshot --cutoff 2026-12-05T13:21:00+08:00
python tools/final_evidence.py python-tests
```

快照匯出會更新 `final/evidence`，不修改正式 SQLite、raw、模型或排程。固定 cutoff 保持資料統計一致；replay 單次耗時與檔案生成時間每次可不同。
