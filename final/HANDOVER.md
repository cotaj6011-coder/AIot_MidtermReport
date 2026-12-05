# ParkLens Final Handover

更新日期：2026-12-05；資料固定截止 2026-12-05 13:21（Asia/Taipei）。交付為臺中資訊型 Agent／GIS＋新北分桶歷史比較。檔案、發布與上傳分別判定，完整狀態見 [交付清單](SUBMISSION_CHECKLIST.md)。

## Source 與已驗證成果

| 範圍 | 內容與入口 |
|---|---|
| 程式／設定 | `src/`、`web/`、`config/`、`tools/`、`examples/`、`tests/` |
| 環境 | `pyproject.toml`、`web/frontend/package.json`、`package-lock.json`；展示 runtime 見 `deployment/requirements-runtime.txt` |
| 文稿 | 4 頁論文、10 頁 DIC3 DOCX／PDF，已逐頁檢查 |
| 簡報／資訊圖表 | 24 頁 PPTX、A3 PDF／PNG，結構與視覺檢查通過 |
| 影片／字幕 | [MP4](video/ParkLens_Final_Presentation.mp4)／[SRT](video/ParkLens_Final_Presentation.srt)；**19:01.223、24,645,154 bytes**；24 頁＋4 段真實 Demo |
| 答辯 | [十題口試與三分鐘 Demo](ORAL_DEFENSE.md) |
| 當次驗證 | [VALIDATION.md](VALIDATION.md)、`evidence/`、`deployment/deployment_validation.json` |
| Source ZIP | [ParkLens_Final_Source_20261205.zip](deployment/release/ParkLens_Final_Source_20261205.zip) |
| 獨立快照 ZIP | [ParkLens_Frozen_Snapshots_20261205.zip](deployment/release/ParkLens_Frozen_Snapshots_20261205.zip) |
| 實驗產物 ZIP | [ParkLens_Experiment_Artifacts_20261205.zip](deployment/release/ParkLens_Experiment_Artifacts_20261205.zip)；[交接說明](EXPERIMENT_HANDOVER.md) |

影片全片解碼、字幕與抽幀驗證已通過；本次真實 user／assistant 訊息匯出與開發紀錄彙整已完成，範圍明列且不含工具推理。所有正式入口見 [README](README.md)。

GitHub remote：<https://github.com/cotaj6011-coder/AIot_MidtermReport>，**首批期末成果已推送至公開 `main` 並驗證（`6cc065e`）**。已依 Source manifest 白名單推送，模型、完整 raw、logs 與影片未公開；其本機交付連結不代表公開 Repository 含有檔案。後續發布狀態見 [PUBLICATION_STATUS.md](PUBLICATION_STATUS.md)。

## Data and Model

| 用途 | 已有內容與狀態 | 檢核／限制 |
|---|---|---|
| 固定快照 Demo | Source／Snapshots ZIP 含兩來源各一個 payload、各一筆 observation，以及小型 SQLite | SHA-256 與截止時間見 `deployment/demo_data/snapshot_manifest.json`；不是完整歷史 |
| 臺中累積歷史 | 原 workspace 的 `data/taichung_capture/capture.sqlite3` 與引用的 `raw/` | 不包含在小型展示 ZIP；完整交接需一致性 SQLite 備份＋raw |
| 新北原始歷史 | 本機月 ZIP、`raw/`、`extracted/` | inventory／manifest 可追溯；接收者取得全量檔案的方式尚未完成 |
| 新北處理資料 | `data/historical/new_taipei_roadside/processed/phase2/` Parquet、JSON／CSV | 既有報告與比較已交付；大型 Parquet 不在展示 ZIP |
| 四個可信權重 | RF／HGB 各兩個 horizon、registry 與小型實驗報告已納入獨立 Experiment ZIP | 四權重及全部成員 SHA-256／大小、內外 manifest 與 checksum 通過；未反序列化或重訓 |
| 舊外來模型 | `models/new_taipei/model.joblib` | UNVERIFIED，不載入、不列入可信權重 |
| 開發與驗證 | `final/logs/`、`final/evidence/` | 記錄實際來源與範圍；對話原文不含工具推理 |

Git 不含大型資料、權重、SQLite、raw 與 JSONL，不能單靠 Repository 連結宣稱全量重現。新北有效 JSONL 363 檔、61,550,068 筆；202511 空月、202512 損壞、202608 缺失保留，不補造。

## Run

已驗證的快速展示路徑：

1. 將 Source ZIP 解壓至**新目錄**，進入 `ParkLens_Final_Source`，不要在原正式資料目錄執行展示初始化。
2. 依 [deployment/README.md](deployment/README.md) 安裝 runtime，執行 `python final/deployment/start_demo.py`；ZIP 已附 `dist/`，直接展示不需要 Node。
3. 開啟 <http://127.0.0.1:8000>，保留離線快照重播，使用已知座標查詢候選與 Trace。
4. 用 `Ctrl+C` 停止；不需安裝或啟用排程。

啟動器只在解壓目錄建立展示 SQLite；已有非展示資料庫就停止。官方擷取額度設為 0，手動更新也不抓新資料。地圖圖磚／地名搜尋仍需要網路。完整 workspace 的安裝、首次來源擷取與新北重建命令另見 [主 README](../README.md)。

**驗證範圍**：乾淨解壓驗證之外，已建立不繼承 system-site-packages 的全新 Windows Python 3.11.9 venv，以 isolated／no-cache 方式從 PyPI 安裝展示 runtime。安裝 exit 0、`pip check` 通過，health／首頁／前端 JS 為 HTTP 200，路邊 replay 回傳 5 個候選；查詢前後 observation／payload／capture event 均維持兩筆，兩來源刷新皆未發網路請求。33 個 runtime 檔案雜湊與實測包一致，見 [fresh_environment_validation.json](deployment/fresh_environment_validation.json) 與 [說明](deployment/FRESH_ENVIRONMENT_VALIDATION.md)。驗證不包含全量訓練依賴重新安裝／重訓，**本機 Docker engine 未測**；Render 平台 Docker 建置與公開部署已另行通過。

## Test and Acceptance

| 項目 | 當次結果 | 證據 |
|---|---|---|
| Python | **53／53 通過**；原測試集，正式 SQLite 唯讀 guard | `evidence/python_tests.json`、`python_tests.log` |
| Frontend | **2／2 通過** | `evidence/frontend_tests.log` |
| Production build | **通過，74 modules** | `evidence/frontend_build.log` |
| 固定 API replay | **8 個情境符合預期**，含拒絕／無候選 | `evidence/replay_summary.csv`、`replay_results.json` |
| 本機 health | HTTP 200、database `ok`、prediction `DISABLED` | `evidence/local_service_health.json` |
| Source ZIP HTTP smoke | **通過**；兩筆觀測、零新擷取 | `deployment/deployment_validation.json` |
| Experiment ZIP | **通過**；31 個交付檔＋MANIFEST，四權重與全部成員雜湊一致 | 同名 `.manifest.json`／`.sha256`；`tools/package_experiment_artifacts.py --verify <ZIP>` |
| 影片 | **通過**；11,412 影格全片解碼、287 段字幕無重疊且與內嵌一致、28 段抽幀 | [VIDEO_VALIDATION.md](video/VIDEO_VALIDATION.md) |
| 全新展示 runtime 安裝 | **通過**；Windows Python 3.11.9 隔離 venv、PyPI 安裝、`pip check` 與 HTTP/replay | [fresh_environment_validation.json](deployment/fresh_environment_validation.json)／[說明](deployment/FRESH_ENVIRONMENT_VALIDATION.md) |
| 全量訓練依賴重裝／本機 Docker | **本次未測** | 展示 runtime 與 Render 平台成功不能外推為完整訓練或本機 Docker 測試 |
| Render 公開 Demo | **已部署／驗證通過**；免費 Docker、新加坡、版本 `5f92cd7` | [Demo](https://parklens-final-demo.onrender.com/)／[公開驗證](deployment/render_public_validation.json) |
| YouTube／iLearning | 影片已發布；作業尚未提交 | [YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。iLearning 須第 7 組組長繳交 |

完整 workspace 可執行 `python tools/final_evidence.py python-tests` 重驗原測試集；前端在 `web/frontend/` 執行 `npm.cmd test`、`npm.cmd run build`。小型展示包未含完整資料與模型，不能要求其中所有資料／模型測試獨立通過。

影片為 H.264 1280×720／10 fps、AAC 44,100 Hz stereo、mov_text 繁體中文字幕三軌。Demo 於 16:35.300 起；字幕逐句近似、非逐字強制對齊。Trace 可視範圍僅標題與第一步頂端；音訊平均 -22.2 dBFS、峰值 -5.0 dBFS，未全片人工聽審。

## 外部交付條件

- GitHub：首批期末成果已推送並驗證（`6cc065e`），後續記錄以 [PUBLICATION_STATUS.md](PUBLICATION_STATUS.md) 為準。
- 公開 Demo：[Render 免費服務](https://parklens-final-demo.onrender.com/) 已部署並通過外部驗證；health／首頁／JS 為 HTTP 200，replay 5 個候選且無刷新、觀測數未變，遠端刷新為 403，prediction `DISABLED`。
- YouTube：[YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。
- iLearning：作業 `/course/homework/77283` 已可進入，目前「交作業」按鈕停用；小組作業須由第 7 組組長繳交，尚未提交。
- 全量歷史資料：須確認實際交付位置與接收權限，展示 ZIP 不取代全量資料移交。

## Interpretation and Limitations

- 30／60 分鐘是 30 分鐘分桶後 1／2 桶；不是任意時刻精確即時 horizon。
- Persistence MAE 0.326757 最佳；RF 整體 RMSE 較低但 MAE 較差，共同 test 9,178,935 筆。
- Validation 未用 fit／調參；4,966／5,047 筆 train／validation label 越界，未 purge／重訓。
- Test 有效觀測率 54.26%，指標條件化於未來可配對；資料表示不能相加。
- 臺中 prediction 停用、source freshness 未驗證；路外每日快照會受共用 stale 門檻拒絕。
- 八週屬生產驗收；真正睡眠／重開機／missed-start recovery 與 SLA 未完整驗證。
