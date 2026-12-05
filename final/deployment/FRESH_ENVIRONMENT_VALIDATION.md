# 全新 Python 3.11 執行環境驗證

結果：**通過**。

本次使用獨立 venv、乾淨解壓的 Source ZIP 與固定兩來源快照，僅安裝 runtime 依賴。沒有安裝訓練依賴、執行 Docker、修改正式資料庫或新增官方停車擷取。

- 測試目錄（保留）：`C:\Users\Justin\Documents\物聯網應用與資料分析\期中報告\final\deployment\_smoke_fresh_20261205_py311`
- Python：`3.11.9`
- Source ZIP SHA-256：`b1b852c3f2cac655d4e59d8cbb46cf2e0e6fa74b19312728eb561c4728267a86`
- requirements-runtime.txt SHA-256：`3af6b12f69abbef210ab780d4eab75e7f809aa206a9299c8ca1911b7d23825ae`
- 安裝 exit code：`0`
- 完整結果：`fresh_environment_validation.json`

## 驗證結果

| 項目 | 結果 |
| --- | --- |
| 新 venv 隔離 | 不使用系統 site-packages，安裝前沒有 FastAPI 等應用套件 |
| runtime 安裝及 pip check | 固定版本安裝成功，依賴一致性通過 |
| /api/health、首頁與前端資產 | HTTP 200，資料庫正常 |
| 路邊固定快照 replay | HTTP 200，5 個候選，prediction 為 DISABLED |
| 外部擷取抑制 | refresh 回應兩來源 network_request=false；測試前後 observations/payloads/capture_events 均為 2 |
| 測試服務 | 獨立 127.0.0.1 空閒 port，測試後已停止自己的 helper |

這是 Windows Python 3.11 的全新 runtime 安裝與 HTTP 檢查，不等於 Docker build、瀏覽器完整互動測試、全量訓練重現或公開部署。套件安裝需要網路；固定座標 replay 沒有請求官方停車 API。


## 最新 Source ZIP 對照

執行驗證後另核對最新 Source ZIP 的 33 個 runtime 檔案 SHA-256，應用程式、設定、前端建置、初始化／啟動器與 runtime requirements 全部一致。新增文件沒有被冒稱為重新啟動測試；實際啟動的 ZIP 版本仍以上列 SHA-256 為準。

- 最新 Source ZIP SHA-256：`b1b852c3f2cac655d4e59d8cbb46cf2e0e6fa74b19312728eb561c4728267a86`
- 最新 ZIP bytes：`6036203`
