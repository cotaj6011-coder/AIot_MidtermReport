# Phase 2 新北市停車預測訓練與驗證報告

## 結論

Phase 2 已用全量 61,550,068 筆有效 JSONL 完成清理、30 分鐘時間序列、30／60 分鐘預測資料、Baseline、Random Forest、HistGradientBoosting、共同測試集評估及本地模型權重。測試集共 9,178,935 筆；依 MAE 最佳模型是 **Persistence**，複雜模型沒有優於 Baseline，因此不得宣稱 ML 帶來預測改善。

本結果僅證明新北市歷史資料建模實驗，不代表臺中市成效。

## 資料處理與識別

| 項目 | 結果 |
|---|---:|
| 原始 JSONL／輸入列 | 363／61,550,068 |
| 30 分鐘有效觀測桶 | 23,939,068 |
| 完整規則網格 | 51,205,980 |
| 明確缺失時間桶 | 27,266,912 |
| 監督式 30／60 分鐘樣本 | 43,384,609 |
| 日期範圍 | 2025-05-02 15:30 ～ 2026-11-02 23:30（Asia/Taipei） |
| 保守複合實體 | 2,147 |
| 空白 ID 變體 | 45 |
| ID 對多名稱／名稱對多 ID | 426／87 |

路段鍵由 NFC 正規化、去除外部空白後的「ID＋名稱」計算 SHA-256 前 24 碼；raw 欄位不修改。這個設計刻意不把多對多對應猜成同一路段。UTF-8 code point 驗證未發現 replacement character；早期報告看到的亂碼是終端編碼顯示問題。完整對照在 `identity_mapping.parquet`，解析決策在 `identity_resolution.parquet`。

缺少的 202608、空的 202511、損壞的 202512 與其他缺日均保留為缺失，不補零、不插值。`regularized.parquet` 以 `valid_observation`／`missing_observation` 明確標記。

## 特徵、目標與切分

- 桶內取最後一筆有效觀測；時間轉為 Asia/Taipei 並向下取整至 30 分鐘。
- 目標是同一路段精確 +30 或 +60 分鐘的 `AvailableSpaces`；未存在精確目標者不進入監督式資料。
- 特徵只含預測時已知的當下容量、精確過去 lag、cutoff 前 rolling/history 與日曆週期。
- 全域時間順序切分：train 截止 2026-06-01 01:30、validation 截止 2026-07-31 06:30，之後為 test。
- Train／validation／test 為 25,072,871／9,132,803／9,178,935 筆，所有模型共用相同 test rows。

## 真實測試結果

### 整體 30＋60 分鐘

| 模型 | MAE | RMSE | 批次推論時間（秒） |
|---|---:|---:|---:|
| Persistence | **0.326757** | 1.295137 | 0.0084 |
| Random Forest | 0.402669 | **1.257068** | 0.7137 |
| HistGradientBoosting | 0.537539 | 2.128264 | 14.2246 |
| Historical Mean | 2.574218 | 6.863792 | 0.1032 |
| Historical Median | 2.609080 | 8.614173 | 0.1010 |

推論時間是在測試資料已載入記憶體後的批次運算時間；不含 Parquet I/O。Random Forest 每棵樹使用與完整 train split 等大的標準 bootstrap，HistGradientBoosting 使用完整 train rows；沒有以抽樣資料集替代全量訓練分割。

### 預測距離

| 模型 | 30 分鐘 MAE / RMSE | 60 分鐘 MAE / RMSE |
|---|---:|---:|
| Persistence | **0.264307 / 1.111178** | **0.391783 / 1.462294** |
| Random Forest | 0.333882 / **1.086713** | 0.474294 / **1.412788** |
| HistGradientBoosting | 0.459983 / 2.032431 | 0.618295 / 2.223666 |
| Historical Mean | 2.562146 / 6.833239 | 2.586788 / 6.895461 |
| Historical Median | 2.595715 / 8.580865 | 2.622997 / 8.648718 |

Persistence 在 MAE 明確最佳；Random Forest 僅在 RMSE 略低，未通過「MAE 優於 Persistence」條件。60 分鐘、平日與尖峰誤差均高於 30 分鐘、週末與離峰。完整行政區、路段、平假日與尖離峰結果在 `model_metrics.csv`。

## 模型與安全性

新訓練權重位於 `models/new_taipei/phase2/`，包含 30／60 分鐘各一個 Random Forest 與 HistGradientBoosting。`model_registry.json` 保存四個 SHA-256；`predict.py` 只在雜湊符合 registry 時載入這些本地可信產物。

舊 `models/new_taipei/model.joblib` 來源、訓練資料、版本與時間切分仍無法證明，且 Notebook 不含訓練流程，因此維持 **UNVERIFIED**，全程未反序列化，也未納入比較。

## 重現方式

```powershell
python tools/phase2_pipeline.py build --reset
python tools/phase2_pipeline.py features
python tools/phase2_pipeline.py train
python tools/phase2_pipeline.py benchmark-baselines
python -m unittest discover -s tests -v
```

主要產物：

- `data/historical/new_taipei_roadside/processed/phase2/build_report.json`
- `data/historical/new_taipei_roadside/processed/phase2/identity_report.json`
- `data/historical/new_taipei_roadside/processed/phase2/feature_report.json`
- `data/historical/new_taipei_roadside/processed/phase2/training_report.json`
- `data/historical/new_taipei_roadside/processed/phase2/model_metrics.csv`
- `models/new_taipei/phase2/model_registry.json`

## 未解決限制與下一階段

- 缺月、損壞月與缺日沒有可信來源可修復；缺失比例高，且存在資料期間斷層。
- 多對多路段識別與空白 ID 缺少官方權威對照，現在的複合鍵避免誤合併，但可能把實際同一路段拆開。
- Persistence 已勝過 ML 的 MAE，Agent 現階段應以 Persistence 為預設，資料不足時 abstain；不可為提高分數挑選有利樣本。
- 下一階段應蒐集臺中至少 8 週連續資料、建立官方路段主檔與即時 arrival ground truth，再驗證跨城市泛化、滿位風險與 Top-k 推薦；新北結果不可外推成臺中成果。
