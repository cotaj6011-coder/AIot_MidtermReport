# 新北市路邊停車資料整合報告

## 結論

已保留來源檔並完成可續跑解壓、全量 JSONL 品質檢查及模型／Notebook 靜態相容性檢查。16 個月份含有效資料，共 363 個 JSONL、61,550,068 筆、25,985,581,936 bytes。未執行不受信任的 `model.joblib`，亦未進行推論。

## 來源與落地位置

| 類型 | 落地位置 | 說明 |
|---|---|---|
| 原始月 ZIP | `data/historical/new_taipei_roadside/raw/` | 保留原檔並以 SHA-256 驗證複製 |
| 解壓 JSONL | `data/historical/new_taipei_roadside/extracted/YYYYMM/` | 分月保存，不修改內容 |
| 清單與品質結果 | `data/historical/new_taipei_roadside/processed/` | manifest、品質、涵蓋率、欄位字典與清理決策 |
| 模型 | `models/new_taipei/model.joblib` | 保留但不載入；Git 忽略 |
| Notebook | `notebooks/new_taipei/parking_interval_forecast.ipynb` | 保留原檔，可納入版本控制 |

來源月份範圍為 202505–202611，但有以下例外：

- `202608.zip`：來源不存在。
- `202511.zip`：ZIP 有效但只含目錄，沒有資料檔。
- `202512.zip`：不是有效 ZIP，無法解壓。

解壓程式會阻擋 Zip Slip，驗證 CRC、檔案大小與 SHA-256，以 `.partial` 暫存後原子置換；manifest 已完成的檔案會跳過，可安全續跑。

## 全量資料品質

| 指標 | 結果 |
|---|---:|
| JSONL 檔案 | 363 |
| 總列數／有效 JSON | 61,550,068 / 61,550,068 |
| 無效 JSON／空白列 | 0 / 0 |
| 完全重複紀錄 | 0 |
| 實際蒐集時間 | 2025-05-02T07:31:35+00:00 ～ 2026-11-02T15:53:40+00:00 |
| 無效時間戳 | 0 |
| `AvailableSpaces > TotalSpaces` | 0 |
| 負容量值 | 0 |
| 不同路段 ID／名稱 | 989 / 2,013 |

主要 schema 有 9 個欄位：`ParkingSegmentID`、`ParkingSegmentName`、`TotalSpaces`、`AvailableSpaces`、`Availabilities`、`ServiceStatus`、`FullStatus`、`ChargeStatus`、`DataCollectTime`。其中 61,549,880 筆具備全部欄位，188 筆缺少 `Availabilities`；未擅自補值或刪除。

資料涵蓋並非每月完整：202505、202506、202507、202508、202509、202510、202604、202605、202610 分別缺 20、4、1、4、6、17、15、26、3 個日檔；其餘有資料的月份日檔完整。逐日清單見 `monthly_coverage.json`。

高風險資料問題：Phase 2 重新以 UTF-8 及 Unicode code point 驗證後，來源名稱沒有 replacement character；先前看到的「亂碼」是 Windows 終端顯示編碼問題，不是來源資料損壞。最終識別盤點為 426 個路段 ID 對應多個名稱、87 個名稱對應多個非空 ID，另有 45 個空白 ID 變體。因缺乏官方對照表，保留原值並採 ID＋名稱保守複合鍵，不做臆測合併。

## 模型與 Notebook

- `model.joblib` SHA-256：`64d62b820840ddd64fc1ee37ce334a0fddac576071e43f3e02e1a5e70704c204`。
- 僅做壓縮格式與 pickle 字串靜態檢查，推測模型為 `HistGradientBoostingRegressor`；全程未反序列化。
- Notebook 共 5 個 code cells，語法檢查通過，會呼叫 `joblib.load`。
- Notebook 推測使用 8 個特徵：總車位、半小時週期 sin/cos、星期週期 sin/cos、月份週期 sin/cos、週末旗標；輸出為可用率乘上 `latest_total`。
- 訓練期間、套件版本、訓練 schema 與時間切分未提供；`latest_total` 的時間截止點也未定義，存在資料洩漏風險。
- 相容性狀態為 `not_validated`；基於安全理由未執行 Notebook 或推論。

## 資料集邊界

本次新北市路邊停車歷史資料獨立存放，不與專案既有的臺中停車資料或 Birmingham 停車資料混合。三者的地理範圍、欄位定義與用途應分開處理。

## 產物索引

- `integration_manifest.json`：來源、雜湊、解壓狀態與檔案清單。
- `data_quality_report.json`：全量掃描統計。
- `monthly_coverage.json`：分月檔案、列數、日期範圍與缺日。
- `data_dictionary.json`：欄位型別、缺漏與數值範圍。
- `cleaning_decisions.json`：保留、清理與不修改的決策。
- `model_compatibility_report.json`：模型與 Notebook 安全靜態檢查結果。

大型原始 ZIP、JSONL、模型與掃描用 SQLite 均由 `.gitignore` 排除；報告、manifest、品質摘要與 Notebook 可納入版本控制。
