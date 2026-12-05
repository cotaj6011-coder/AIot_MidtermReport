# Phase 2.5 模型可信度稽核與臺中資料蒐集準備

## 最終判定

| 項目 | 判定 | 說明 |
|---|---|---|
| Phase 2 離線模型比較 | **CONDITIONALLY TRUSTWORTHY** | horizon、特徵 cutoff 與測試時間順序正確，未發現 test leakage；但評估條件化於未來有觀測，且零變化比例高 |
| Phase 2 生產模型 | **NOT READY** | Persistence 整體 MAE 最佳，缺月／缺日與 missingness selection bias 尚未解決 |
| 臺中擷取工具 | **READY FOR SCHEDULED PILOT** | 真實 API、去重、續跑、重試、raw 保存、SQLite、日誌與警示紀錄已驗證 |
| 臺中訓練資料 | **NOT READY** | 僅三次短間隔擷取；來源 timestamp 與實際更新頻率仍 UNVERIFIED，未達 8 週 |
| Phase 3 Agent | **LIMITED GO** | 可進行擷取 pilot、資料品質與資訊模式 Agent；不可進入臺中正式預測／推薦成效宣稱 |

## Phase 2 可信度稽核

稽核直接使用既有 43,384,609 筆監督式 Parquet 與已訓練模型，沒有重新建資料或訓練。完整機器可讀結果為 `phase2_5_audit.json`。

### 時間與洩漏

- `target_time` 不在未來：0 筆。
- horizon 不等於精確 +30／+60 分鐘：0 筆。
- 重複 `(entity, bucket_time, horizon)`：0 筆。
- 特徵只含當下可得容量、精確過去 lag、截止當下以前的 rolling/history 及日曆資訊；沒有 target 或 future 欄位。
- 4,966 筆 train label 超過名義 train cutoff；5,047 筆 validation label 超過名義 validation cutoff，最多是 horizon 的 60 分鐘。模型未用 validation 訓練或調參，所有 train label 仍早於 test 約兩個月，因此未形成 test leakage；但下一次正式訓練必須用 `target_time <= split_end` 做 purged split。

### Persistence 為何勝出

| Horizon | 零變化比例 | Persistence MAE/RMSE | Random Forest MAE/RMSE |
|---|---:|---:|---:|
| 30 分鐘 | 85.35% | **0.2643** / 1.1112 | 0.3339 / **1.0867** |
| 60 分鐘 | 80.75% | **0.3918** / 1.4623 | 0.4743 / **1.4128** |

Persistence 對零變化列的誤差必然為 0；Random Forest 在零變化列的 MAE 為 0.1037（30 分鐘）與 0.1484（60 分鐘），因此整體 MAE 被大量穩定樣本主導。

Random Forest 在真正變動的子集較有價值：

| 絕對變動 | 30 分鐘 Persistence → RF MAE | 60 分鐘 Persistence → RF MAE |
|---|---:|---:|
| 1 格 | 1.0000 → **0.9312** | 1.0000 → **0.9348** |
| 2–4 格 | 2.4983 → **2.3315** | 2.5479 → **2.2981** |
| ≥5 格 | 8.0654 → **7.3815** | 8.1460 → **7.1610** |

這解釋了 RF 的 RMSE 較低但 MAE 較高：它減少部分大誤差，卻對大量不變樣本引入小誤差。近滿位（當下剩餘 ≤2 格）時，Persistence 的 MAE 仍較低：30 分鐘 0.0793 對 RF 0.1240；60 分鐘 0.1198 對 RF 0.1800。現階段不可用整體 RMSE 略低來宣稱 RF 全面較好。

### 評估偏差與資料斷層

- Test 期間完整規則網格 9,220,933 列，只有 5,003,088 列有有效觀測，觀測率 54.26%。監督式評估又要求精確 future observation，因此指標代表「可配對樣本」，不是所有應預測時刻。
- 全資料有 1,760,694 個大於 30 分鐘的 entity gap；最大斷層 78 天 5 小時。≥7 天 gap 9,580 個，≥30 天 gap 5,893 個。
- 測試集 2,055 個實體；每實體樣本 30～5,483，中位數 5,483。前 10% 實體占 12.31%，整體沒有被少數路段壟斷，但少數短生命週期路段樣本不足。
- 202511 空月、202512 損壞與 202608 缺失沒有被補造；這些斷層限制長期泛化。

## 臺中 API 真實擷取

官方來源為[臺中市路邊剩餘車位](https://data.gov.tw/dataset/158166)與[臺中市停車場資訊](https://data.gov.tw/dataset/83931)。兩個端點各擷取三次；相同 SHA-256 只記錄 event，不重複保存 raw，品質警示已寫入本地 alert log。

| 來源 | 真實筆數 | 唯一鍵 | 重複鍵 | Payload | 來源時間 |
|---|---:|---|---:|---|---|
| 路邊 | 10,165 | `(Section_ID, PS_ID)` | 0 | 3 events／2 distinct | 未提供 |
| 路外 | 1,413 | `ID` | 0 | 3 events／1 distinct | 未提供 |

路邊 schema 已確認含 `Section_ID`、`PS_ID`、`PS_type`、`Lat`、`Lng`、`status`、`CountyCode`、`AgencyCodes`。路外 schema 含 `ID`、`Position`、`TotalCar`、`TotalMotor`、`AvailableCarRGB`、`AvailableMotorRGB` 等；它提供顏色狀態而非可直接驗證的數值剩餘位，因此目前不能作正式數值 Ground Truth。

兩者都沒有來源更新 timestamp、ETag 或 Last-Modified。路邊兩個 distinct payload 首次出現相隔約 3.88 分鐘，但只有一個 interval；路外三次均相同。這不足以驗證 advertised cadence，更新頻率與 freshness 維持 **UNVERIFIED**。

## 擷取啟用方式

工具是 one-shot，不會建立無限制背景服務：

```powershell
python tools/capture_taichung.py --source all --max-retries 2 --timeout 30
python tools/monitor_taichung.py
```

正式 pilot 建議由使用者明確設定 Task Scheduler 每 10 分鐘呼叫一次，先執行 24 小時；之後以「不同 payload 首次出現時間」估計實際 cadence，不能把重複 response 當成新 snapshot。

資料保存與監控：

- 不可變 raw JSON：`data/taichung_capture/raw/<source>/YYYY/MM/DD/`
- 去重與事件：`capture.sqlite3`
- 執行日誌：`logs/capture.jsonl`
- 品質／擷取失敗：`alerts/alerts.jsonl`
- 最新摘要：`latest_capture_report.json`、`quality_status.json`

## Ground Truth 與 Go/No-Go

規格位於 `config/taichung_quality_policy.json`：

- Prediction key 保存來源、entity、issued time、target time、horizon、模型雜湊與 feature cutoff。
- Ground Truth 配對同一 entity 在 `[target-5 分鐘, target+10 分鐘]` 的第一筆有效觀測；找不到即 `missing`，不得補零。
- 至少 8 個連續週、主要 entity coverage ≥90%、來源時間與鍵契約確認、purged chronological split、無嚴重品質警示後才能訓練。
- 正式模型還須 MAE 比 Persistence 改善至少 5%，並在預先定義的近滿位事件達 Recall ≥0.80；否則 Agent 使用即時資訊／Persistence、揭露不確定性並允許 abstain。

## Phase 3 進入條件

目前可開始：擷取 pilot、schema 版本化、品質 dashboard、Ground Truth pairing 與 Agent 的 current-information 模式。

目前不可開始：臺中正式 ML 訓練、預測成效宣稱、Top-k 改善宣稱或 production deployment。至少需完成 24 小時 cadence 驗證與 8 週連續歷史，再重新做 purged split 評估。
