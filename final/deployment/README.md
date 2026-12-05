# ParkLens 可重現展示包

此包沿用專案既有 FastAPI 與 React／Leaflet 前端，附 **2026/12/05 13:21（台灣時間）截止以前的兩來源固定快照**。只有 2 筆 source observations，**不是 live 資料、完整歷史或訓練資料集**。

## 老師快速啟動

從公開 GitHub 使用 **Code → Download ZIP** 取得的新副本已含 `demo_data` 與 `dist`；解壓並進入專案根目錄後，可直接從下方第 2 步建立 venv、安裝 runtime、啟動 Demo，不必先取得未公開的 Source ZIP。

1. 將 `ParkLens_Final_Source_20261205.zip` 解壓到**新目錄**，進入 `ParkLens_Final_Source`。
2. 安裝 Python 3.11，在該目錄執行：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r final/deployment/requirements-runtime.txt
.venv\Scripts\python final/deployment/start_demo.py
```

Linux／macOS 將 `.venv\Scripts\python` 改為 `.venv/bin/python`。

3. 開啟 <http://127.0.0.1:8000>，保留「離線快照重播展示」，使用預設座標查詢；可選路邊、調整半徑與步行上限，檢視證據與決策 trace。按 Ctrl+C 結束。

ZIP 已附測試通過的 `web/frontend/dist`，本機展示不需要 Node。若要重建前端，在 `web/frontend` 執行 `npm ci`、`npm run build`；`package-lock.json` 已保留。

啟動器只會建立解壓目錄內的展示資料庫，既有非展示資料庫會使它停止，不會覆寫。啟動時沿用既有 quota 機制把允許擷取次數設為 0，因此手動更新／取消重播不會取得新官方資料。**不要在原本的正式資料目錄執行本啟動器。**

## 展示限制

- 兩來源各 1 筆觀測、各 1 個 payload；資料時間與 SHA-256 在 `demo_data/snapshot_manifest.json`。
- 路邊快照有 10,186 筆車格資料；路外有 1,436 筆場站資料。這是單次筆數，不能拿來替代報告的累積統計。
- 預測仍為 `DISABLED`；未知費率、來源更新時間與路外精確剩餘位數保持未知。
- 既有共用 30 分鐘 stale 門檻會拒絕時間較早的路外快照，路外單獨重播可能無候選；此包不改寫這項產品行為。
- 地圖底圖與文字地理編碼使用既有外部服務，需要網路；固定座標查詢、結果列表與 trace 不需要抓取官方停車 API。
- 完整 Python 53 項測試的通過證據來自完整 workspace；其中資料／模型測試依賴未打包的大型歷史與權重，因此不能把小型展示包稱為完整訓練重現包。

## 全新展示 runtime 驗證

2026-12-05 已於全新隔離 Windows Python 3.11.9 venv，從 PyPI 安裝 `requirements-runtime.txt`，不繼承 system-site-packages。安裝 exit 0、`pip check` 通過；乾淨解壓服務的 health、首頁、前端 JS 為 HTTP 200，路邊 replay 回傳 5 個候選且 prediction 保持 `DISABLED`。查詢前後 observation／payload／capture event 都維持兩筆，兩來源刷新皆為 `network_request=false`。

已核對 33 個 runtime 檔案與實測包雜湊一致。證據見 [fresh_environment_validation.json](fresh_environment_validation.json) 與 [FRESH_ENVIRONMENT_VALIDATION.md](FRESH_ENVIRONMENT_VALIDATION.md)；測試 helper 已停止，測試目錄保留。先前沿用既有依賴的乾淨目錄 smoke 另保存在 `deployment_validation.json`。

此結果驗證**展示 runtime** 的全新安裝與服務，不包含全量訓練依賴重新安裝、模型重訓或本機 Docker engine 測試。

## Docker 設定

已附多階段 Dockerfile、runtime 版本鎖定與 Compose。於解壓根目錄執行：

```powershell
docker compose -f final/deployment/compose.yaml up --build
```

開啟 <http://127.0.0.1:8000>；結束使用 `docker compose -f final/deployment/compose.yaml down`。

Docker build 會下載官方 Node／Python image、npm 與 PyPI dependencies。本機沒有 Docker／Podman 引擎，**本機 Docker engine 未測**。Render 平台已實際完成 Docker 建置與部署（首次建置 1 分 1 秒）；這與 Windows Python 展示 runtime／HTTP 驗證分開記錄。

Compose 只發布至本機 `127.0.0.1:8000`。**[Render 免費 Web Service](https://parklens-final-demo.onrender.com/)** 已部署於新加坡，Dashboard 為 Live，部署 commit `5f92cd77370094119fb088374b9638c1c1d2b4c8`。外部 health／首頁／JS 為 HTTP 200，replay 5 個候選、prediction `DISABLED`、無刷新且觀測數未變；遠端刷新回應 403。證據：[render_public_validation.json](render_public_validation.json)／[文字摘要](render_public_validation.txt)。CUA 另確認 UI 查詢有 10 個候選及 11 步 Trace。

UI／API 的 `bind_policy=localhost-only` 是既有硬編碼文字，不能據此宣稱公開查詢只限本機；此處只記錄限制，未更改產品。

GitHub 的**首批期末成果已推送至現有公開 `main` 並驗證（`6cc065e`）**。公開內容採 Source manifest 白名單，不含模型權重、完整 raw、logs 或影片；後續狀態見 [PUBLICATION_STATUS.md](../PUBLICATION_STATUS.md)。

## 內容與資料來源

- Source ZIP：應用程式、前後端依賴、build 後前端、必要報告／數據／圖表，以及小型 demo_data。
- Snapshot ZIP：相同兩來源資料與全新小型 SQLite，方便獨立檢查。
- 排除 `.git`、`node_modules`、venv、正式 raw／capture DB、歷史 Parquet、模型權重、執行 log、對話 log、`.env` 與 credential 檔；影片另由期末交付資料夾提供。
- 原始官方資料出處與既有授權紀錄：`final/evidence/provenance.json`。展示快照保留原始 bytes 與 hash，沒有改成「現在」的時間戳。
- 包內 `package_manifest.json` 列出打包內容及 SHA-256；原工作目錄另提供 `release_manifest.json`，列出兩個 ZIP 的大小與 SHA-256（避免自我參照，不放入 Source ZIP）。

在原完整 workspace 執行 `python tools/package_final.py` 可重新產生 ZIP。此步只讀正式 SQLite，寫入 `final/deployment`；不會 capture、訓練、commit 或 push。
