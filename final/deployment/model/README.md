# 臺中推論模型載入位置

部署時此目錄會複製到容器的 `models/taichung/`。`portable_model.json` 是 `python -m tools.train_taichung` 產生的純 JSON 模型權重（約 200 KB）；不含原始逐筆資料，也不需要 scikit-learn 作為線上依賴。

此特定輕量 JSON 檔案已納入公開 GitHub Repository 與 Render 部署包中，以支援臺中 +30／+60 分鐘 `EXPERIMENTAL` 預測與校準風險顯示；若無此檔案服務仍可啟動並回傳 `DISABLED`。其餘大型模型權重（`models/`）、訓練資料或原始歷史資料仍維持排除不公開。
