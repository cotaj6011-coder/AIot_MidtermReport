# New Taipei Roadside Parking History

此資料集用於歷史資料管線、品質分析與跨城市方法驗證，不是臺中資料。

## Reproduce

將來源月 ZIP 放在 workspace 的 `新北市路邊停車路段剩餘位歷史資料/`，執行：

```powershell
python tools/integrate_new_taipei.py all
```

工具會複製並驗證原始檔、拒絕 Zip Slip、逐檔 CRC 驗證、失敗重試，並把每個完成項目寫入 `processed/integration_manifest.json`。重新執行會跳過大小與 CRC 均一致的既有成果。

`raw/`、`extracted/`、`processed/record_fingerprints.sqlite3` 不提交 Git。可提交的 JSON 報告不含完整原始紀錄。

## Phase 2

```powershell
python tools/phase2_pipeline.py build --reset
python tools/phase2_pipeline.py features
python tools/phase2_pipeline.py train
python tools/phase2_pipeline.py benchmark-baselines
```

`processed/phase2/identity_mapping.parquet` 保存 raw 與 normalized 路段對照；`features/regularized.parquet` 以 null 和旗標保存缺失，不補零。正式結果見專案根目錄 `PHASE2_REPORT.md`。

