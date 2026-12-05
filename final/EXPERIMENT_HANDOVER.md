# 新北離線實驗交接

本交接包保存四個由本專題 Phase 2 管線產生的模型、模型登錄、既有實驗指標與資料處理紀錄，供離線核對權重及已保存結果。它不包含全量重訓資料，也不是公開資料下載包。

- 交接包：`deployment/release/ParkLens_Experiment_Artifacts_20261205.zip`
- 檔案清單與 SHA-256：同目錄的 `ParkLens_Experiment_Artifacts_20261205.manifest.json`
- ZIP 本身的 SHA-256：同目錄的 `ParkLens_Experiment_Artifacts_20261205.sha256`
- 證據統計截止：2026-12-05 13:21（Asia/Taipei）；歷史模型沿用既有實驗，並未重新訓練

## 交付內容與驗證範圍

| 內容 | 可以核對的事項 |
| --- | --- |
| `models/new_taipei/phase2/` 四個 `.joblib` 與 `model_registry.json` | Random Forest 與 HistGradientBoosting，各含後一桶／後二桶模型；檔案 SHA-256 必須與既有 registry 相符 |
| `data/historical/new_taipei_roadside/processed/` 小型 JSON／CSV | 原始檔清單、整合進度、品質、識別、特徵、訓練、模型指標與 Phase 2.5 稽核 |
| `final/evidence/` 模型指標與摘要 | 固定截止時間的摘要、整體與分層模型指標、來源雜湊紀錄 |
| `PHASE2_REPORT.md`、`PHASE2_5_REPORT.md` | 解釋既有實驗方法、結果與限制 |
| `predict.py`、資料管線與依賴設定 | 查閱既有推論入口與實驗處理方法；完整專案另外交付 |

打包工具只讀取檔案並計算雜湊，未反序列化任何模型。四個權重通過 registry SHA-256 比對後才會納入，ZIP 內每個檔案也會重新驗證。這證明交付位元與已登錄本機成果一致，不代表本次重新訓練、重新計算全部測試指標，或已完成跨環境推論測試。

未納入舊的 `models/new_taipei/model.joblib` 與 `新北停車完整模型/model.joblib`；兩者的來源／訓練仍未驗證。`source_inventory.json` 與 `model_compatibility_report.json` 保留舊模型的歷史稽核文字，並不表示 ZIP 含有或認可信該權重。

## 使用與校驗

在原專案根目錄執行，驗證只使用 Python 標準函式庫：

```powershell
python tools/package_experiment_artifacts.py --verify final/deployment/release/ParkLens_Experiment_Artifacts_20261205.zip
Get-FileHash final/deployment/release/ParkLens_Experiment_Artifacts_20261205.zip -Algorithm SHA256
```

第一個命令核對 ZIP 全部成員、大小、SHA-256，以及四個模型與 ZIP 內 registry 的一致性；第二個命令可與 `.sha256` 檔比較。解壓縮後最上層資料夾為 `ParkLens_Experiment_Artifacts`，內部保留專案相對路徑。從解壓縮目錄也可用隨附的 `tools/package_experiment_artifacts.py --verify <ZIP路徑>` 校驗原 ZIP，不需載入模型。

若要重跑推論，應先與完整原始碼交接包對齊依賴及特徵契約；`predict.py` 在載入模型前也會檢查 registry。這份 ZIP 不包含準備好的測試特徵列，因此不能單憑解壓縮宣稱完整測試集已重算。

## 完整歷史原檔的本機位置

下列是目前這台電腦的資料位置，未打包至本 ZIP。新北歷史原檔的公開來源網址、取得授權與再散布權限尚未驗證；檔案存在與雜湊紀錄不構成對外發布許可。

| 資料階段 | 本機完整路徑 |
| --- | --- |
| 原始月 ZIP 來源 | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\新北市路邊停車路段剩餘位歷史資料\` |
| 管線保存的原始 ZIP 副本 | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\data\historical\new_taipei_roadside\raw\` |
| 已解壓 JSONL | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\data\historical\new_taipei_roadside\extracted\` |
| 觀測 Parquet | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\data\historical\new_taipei_roadside\processed\phase2\observations\` |
| 網格與特徵 Parquet | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\data\historical\new_taipei_roadside\processed\phase2\features\` |
| 去重資料庫 | `C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\data\historical\new_taipei_roadside\processed\record_fingerprints.sqlite3` |

現存 18 個來源月檔為 `202505.zip`、`202506.zip`、`202507.zip`、`202508.zip`、`202509.zip`、`202510.zip`、`202511.zip`、`202512.zip`、`202601.zip`、`202602.zip`、`202603.zip`、`202604.zip`、`202605.zip`、`202606.zip`、`202607.zip`、`202609.zip`、`202610.zip`、`202611.zip`。其中 2025/11 是空包，2025/12 不是有效 ZIP，2026/08 缺檔；涵蓋日期不代表每日連續。逐檔 SHA-256 與解壓狀態見隨附 `source_inventory.json`、`integration_manifest.json`。

全量重訓還需要上述合法取得的原始資料、衍生特徵或足夠的重建資源，以及完整專案環境。資料整合與訓練命令見 `data/historical/new_taipei_roadside/README.md` 及 `PHASE2_REPORT.md`；本次交接沒有執行這些命令。

## 解讀既有結果的限制

1. 臺中是資訊服務與持續擷取；本包的新北模型只用於歷史分桶離線比較，沒有部署成臺中預測。
2. 30／60 分鐘指未來一個／兩個 30 分鐘時間桶的標籤差，不保證原始觀測恰好相隔該時距。原始 `training_report.json` 的 `target` 仍保留歷史字串 `exact +30/+60 minutes`，必須配合本說明與最新稽核解讀，不將其當成精確 wall-clock 證據。
3. 共同測試樣本數為 9,178,935；Persistence 整體 MAE 最低，Random Forest 的 RMSE 較低。變動子集較佳不代表整體或實際抵達推薦較佳。
4. 測試期網格有效觀測率為 54.26%，評分另要求未來桶可配對。4,966 筆 train label 與 5,047 筆 validation label 超過各自名義切分邊界，正式重驗仍需處理 purged split 與原始觀測時間語意。
5. 本交接沒有公開上傳權重、歷史資料或 ZIP，也未修改 GitHub／部署狀態。
