# ParkLens：臺中智慧停車 AI Agent 與跨城歷史預測比較

ParkLens 是一個 **POC 概念驗證** 級別的智慧停車領域 AI Agent（聚焦臺中核心熱點與公開開放資料），以「**一鍵找附近車位 → 缺資訊／無解只問一題 → 遇滿保留條件改選 → 本機無個資隱性回饋閉環**」為核心互動，並支援繁體中文文字、語音與可收合的進階條件表單。臺中一般路邊車格另有 +30／+60 分鐘抵達滿位風險校準模型（`EXPERIMENTAL`，`production_go = false`）。新北 6,155 萬筆歷史資料僅用於獨立的離線基準實驗，絕不混用至臺中。

**2026-12-20（V2 改版）狀態**　依 12/16 課堂老師反饋已完成 V2 重構（一鍵停車＋單題追問＋隱性回饋＋PDCA / Heartbeat QC 雙層閉環）、18 頁 2020 A–Z SOP 簡報、3 頁英文會議論文草稿、8 頁 DIC3 期末報告、A3 向量資訊圖表與 **08:09 新版專題影片**（`< 10 min`）。固定資料統計截止時間維持 `2026-12-05 13:21`（Asia/Taipei）。[GitHub main](https://github.com/cotaj6011-coder/AIot_MidtermReport) 目前遠端仍停在 `60aad9f`；[Render 公開 Demo](https://parklens-final-demo.onrender.com/) 預設重播固定快照，將於 push `main` 後自動同步 V2 前端。

第 7 組 [iLearning 期末作業](https://lms2020.nchu.edu.tw/course/homework/77283) 占 15%，**2026-12-26（六）23:59 截止**，由組長繳交，不接受遲交。無須再次上台報告，僅需完成上傳與推播。

## 成果與交付入口（V2 同步版）

| 項目 | 現有證據與界線 |
|---|---|
| V2 臺中 AI Agent／GIS | 預設收合 10 欄位表單，改以「一鍵找附近車位」啟動；缺地名不猜預設改拋 4 顆熱點鈕；無解僅問 1 題單選；遇滿位保留原條件排除改選；具本機無個資隱性回饋面板與 6 步導覽 |
| 臺中風險校準實驗 | 1,227,836 筆有效觀測（361 路段），Isotonic 校準 ECE `0.0045`（+30m）／`0.0056`（+60m），匯出 200 KB `portable_model.json`；1,140 次查詢 +30m Top-1 有位率達 **96.28%**（距排 84.34%）；20 組故障消融驗證通過，見 [實驗紀錄](final/IMPLEMENTATION_COMPLETION.md) |
| 擷取接口與排程 | 透過可抽換 Connector 解耦：**POC 採限速受控輪詢＋本地快取**，商轉介面預留 **Push / MQTT** 訂閱推播；具 SHA-256 內容去重、SQLite WAL 備份及 4 個 Windows 排程 |
| 新北 6,155 萬筆實驗 | 原五方法比較與四個權重見 [實驗交接包](final/EXPERIMENT_HANDOVER.md)。清除跨邊界標籤後完成 [Purged 抽樣重訓與全測試集評估](final/evidence/new_taipei_purged_training.json)，排名完全一致 |
| 論文／DIC3／資訊圖表 | 已同步更新為 V2：3 頁英文會議論文 [PDF](final/paper/ParkLens_Conference_Draft.pdf)、8 頁繁中 DIC3 報告 [PDF](final/report/ParkLens_DIC3_Report.pdf)、A3 向量資訊圖表 [PDF](final/infographic/ParkLens_Infographic.pdf)／[PNG](final/infographic/ParkLens_Infographic.png) |
| 簡報（`< 20 頁`） | 已重整為 **18 頁 2020 A–Z SOP** 架構：公開匿名版 [智慧停車AI_Agent_期末報告.pptx](final/presentation/deliverables/智慧停車AI_Agent_期末報告.pptx)（已通過 `verify_no_names()`）；含姓名課堂繳交版保留於 gitignored `final/presentation/現場報告/` |
| 影片（`< 10 分鐘`） | **已上傳 YouTube（不公開，8:10）**：[https://youtu.be/0dPewN87POY](https://youtu.be/0dPewN87POY)（本地檔：[ParkLens_Final_Presentation.mp4](final/video/ParkLens_Final_Presentation.mp4)＋153 段繁中 [SRT](final/video/ParkLens_Final_Presentation.srt)，待於後台補傳 `.srt` 字幕；已取代舊版 19:01 影片） |
| 開發紀錄 | [12/05 對話匯出](final/logs/20261205_Codex對話匯出.md) ＋ [12/20 V2 改版開發摘要](final/logs/20261220_V2改版開發摘要.md)，總索引見 [開發紀錄彙整](final/logs/開發紀錄彙整.md) |
| 自動化驗證 | **2026-12-20 通過 75 項 Python `unittest`＋11 項前端 `Vitest`（合計 86 項全過）**、TypeScript 型別檢查與 Vite 正式建置 |

[DESIGN.md](DESIGN.md) 說明目前 V2 架構與實作映射；[FINAL_TODO.md](FINAL_TODO.md) 與 [final/SUBMISSION_CHECKLIST.md](final/SUBMISSION_CHECKLIST.md) 記錄 12/26 上傳收尾狀態；[final/HANDOVER.md](final/HANDOVER.md) 提供移機與驗收清單。`proposal/` 與 `PHASE*_REPORT.md` 保留歷史內容。

公開 GitHub 已納入核心程式碼、設定、測試、官方兩來源固定快照與 200 KB 臺中 `portable_model.json`；大型新北／訓練模型權重（`models/`）、完整 raw 與大型 MP4 影片未公開推送。含組員姓名之簡報與預覽圖嚴格鎖於 gitignored `final/presentation/現場報告/`。

### 一鍵重建 V2 交付物腳本（Agent Know-How 封裝）

- 18 頁 A–Z 簡報（雙版＋姓名檢查）：`python tools/build_az_presentation.py`
- 論文草稿＋DIC3 期末報告（雙份＋姓名檢查）：`python tools/build_final_documents.py`
- A3 向量資訊圖表（PDF＋PNG）：`python tools/build_final_infographic.py`
- 08:09 新版專題影片（`< 10 min` 守門＋字幕＋章節文案）：`python tools/build_final_video.py --rebuild-audio`

## 交付包快速重播

GitHub 訪客可用 **Code → Download ZIP** 取得新副本，解壓後進入專案根目錄，依[部署說明](final/deployment/README.md)建立虛擬環境、安裝執行依賴並啟動 Demo。公開副本已含 `demo_data` 與 `dist`，無須另取 12/05 舊版 Source ZIP。

12/05 的 [Source ZIP](final/deployment/release/ParkLens_Final_Source_20261205.zip) 與 [Snapshots ZIP](final/deployment/release/ParkLens_Frozen_Snapshots_20261205.zip) 保留供重播舊版，合計涵蓋路邊、路外各一筆觀測。舊 Source ZIP 未包含後續導覽與臺中研究模型。請在新目錄執行展示初始化，以免混用正式資料。

舊版在全新 Windows Python 3.11.9 虛擬環境通過安裝、`pip check`、首頁、JS 與重播查詢。查詢未新增觀測，33 個執行檔案的雜湊與當時的測試包一致。詳見[驗證紀錄](final/deployment/fresh_environment_validation.json)與[適用範圍](final/deployment/FRESH_ENVIRONMENT_VALIDATION.md)。測試未涵蓋完整訓練依賴、本機 Docker 或此後的程式變更。

## 安裝 Python 與 Node 依賴

所有命令由專案根目錄執行。環境核對使用 Python **3.11.9**；專案有已用於前端建置的 portable Node **24.22.2**（`.tools/` 不納入 Git）。接手電腦須先安裝 Python 3.11 與可執行 Vite 7 的 Node；可使用同版本 Node。`pyproject.toml` 的九個直接 Python 依賴固定版本；前端完整依賴由 `package-lock.json` 固定。

```powershell
python --version
node --version
npm.cmd --version
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -c "import subprocess, sys, tomllib; from pathlib import Path; deps = tomllib.loads(Path('pyproject.toml').read_text(encoding='utf-8'))['project']['dependencies']; subprocess.check_call([sys.executable, '-m', 'pip', 'install', *deps])"
$env:Path = "$PWD\.venv\Scripts;$env:Path"
Push-Location web/frontend
npm.cmd ci
Pop-Location
```

若使用既有 portable Node，先於同一個 PowerShell 設定：

```powershell
$env:Path = "$PWD\.tools\node-v24.22.2-win-x64;$env:Path"
```

Python 核對版本：FastAPI 0.121.3、httpx 0.28.1、Uvicorn 0.38.0、DuckDB 1.4.3、joblib 1.6.0、NumPy 2.4.6、pandas 3.0.6、PyArrow 23.0.1、scikit-learn 1.9.1。前端主要版本為 React 19.2.0、Leaflet 1.9.4、TypeScript 5.9.3、Vite 7.2.2、Vitest 4.0.10。本機完整依賴已核對符合設定；另外的全新 venv 已實測安裝 `requirements-runtime.txt` 並通過服務驗證。該安裝未涵蓋這裡列出的全量訓練依賴，也不是其他作業系統或本機 Docker engine 的測試；Render 平台建置另有公開驗證證據。

## 首次資料初始化與既有資料恢復

Git 包含展示用的 SQLite、兩份原始快照、已建置的 `web/frontend/dist/` 與臺中模型。全量歷史、正式環境 SQLite、完整 raw 及新北模型須另行取得。

### 臺中網站資料

本機已有 `data/taichung_capture/capture.sqlite3` 與 `raw/`。移機時需將 SQLite 一致性備份與引用的 raw 檔一起恢復至相同相對目錄。

後端從 `models/taichung/portable_model.json` 載入研究模型。Docker 建置時會自動複製。若在全新 Git 副本直接用 Python 啟動且需要模型，啟動前執行下列命令。沒有模型時服務仍可展示觀測值，模型狀態為 `DISABLED`。

```powershell
New-Item -ItemType Directory -Force -Path models/taichung | Out-Null
Copy-Item -LiteralPath final/deployment/model/portable_model.json -Destination models/taichung/portable_model.json
```

若要建立獨立的即時資料庫，可在沒有快照的環境擷取兩個來源的第一筆觀測。下列命令會連線官方 API，不會啟動排程。

```powershell
python tools/capture_taichung.py --source all --max-retries 2 --timeout 30
python tools/monitor_taichung.py
```

### 新北歷史與模型

資料來自本工作區既有 `新北市路邊停車路段剩餘位歷史資料/` 月 ZIP。來源月份、各檔 SHA-256、解壓紀錄保存在 `data/historical/new_taipei_roadside/processed/source_inventory.json` 與 `integration_manifest.json`；目前沒有已驗證的公開完整歷史下載連結。首次重建需先取得這批來源檔，再執行：

```powershell
python tools/integrate_new_taipei.py all
python tools/phase2_pipeline.py build --reset
python tools/phase2_pipeline.py features
python tools/phase2_pipeline.py train
python tools/phase2_pipeline.py benchmark-baselines
```

以上命令會重建產物並重訓，網站展示無須執行。現行管線已排除跨越切分邊界的標籤，重跑結果可能與原版表格不同。另可用 `python -m tools.retrain_new_taipei` 重現下方的抽樣重訓。

原版四個模型、registry、指標與小型處理報告已打包為 [Experiment Artifacts ZIP](final/deployment/release/ParkLens_Experiment_Artifacts_20261205.zip)，通過權重與 ZIP 成員的雜湊／大小驗證，詳見 [EXPERIMENT_HANDOVER.md](final/EXPERIMENT_HANDOVER.md)。此包不含原始歷史、Parquet、SQLite 或後續抽樣重訓的權重。

## 網站啟動與 Demo

先建置前端；`npm ci` 已在安裝步驟完成：

```powershell
Push-Location web/frontend
npm.cmd run build
Pop-Location
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
```

開啟 <http://127.0.0.1:8000>；這是前景程序，`Ctrl+C` 停止。若既有排程服務已佔用 8000，直接使用該服務。既有 `tools/start_phase4_demo.ps1` 執行相同 Uvicorn 指令，並先確認 `dist/index.html` 存在。

點選「報告導覽模式」可查看六步操作說明。使用「離線快照重播展示」會保留歷史警語，停車資料不會更新。地圖圖磚、地名搜尋與選用的步行路線仍需要網路。

展示抵達風險時，請使用有持續擷取資料的本機服務，取消重播並查詢「30 分鐘後到台中市政府，找路邊低滿位風險車位」。預測限模型評估結束後、十分鐘內且無故障的路邊一般車格觀測。目前資料模式可能觸發受限擷取，擷取時間無法證明來源更新時間。

也可從命令列重播 Agent 並保存決策紀錄。

```powershell
New-Item -ItemType Directory -Force final/evidence | Out-Null
python tools/run_taichung_agent.py --replay-at-snapshot --query-file examples/phase3_query_roadside.json --decision-log final/evidence/agent_replay_decisions.jsonl
```

查詢輸出為 stdout；決策 log 使用指定路徑。JSONL 目前被 `.gitignore` 排除，交付時需單獨確認有被打包。

## Tests 與驗證

```powershell
python -m unittest discover -s tests
Push-Location web/frontend
npm.cmd test -- --run
npm.cmd run build
Pop-Location
```

2026-12-20 已通過 **Python `unittest` 75／75、前端 `Vitest` 11／11（合計 86 項全過）、TypeScript 型別檢查與 Vite 正式建置**（含 `tests/test_agent_v2_upgrade.py` 與 `web/frontend/src/App.test.tsx` 中一鍵停車、遇滿排除改選、高鐵單題追問與隱性回饋權重適應測試）。

12/05 的 [53 項 Python、2 項前端與 8 個重播案例](final/VALIDATION.md)、[65 項 Python／3 項前端](final/IMPLEMENTATION_COMPLETION.md)及 12/14 的 70／7 驗證紀錄均屬於歷史版本，供版本追溯參考。

查看本機 Windows 排程狀態可執行下列命令，固定快照展示不依賴排程。

```powershell
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/status_all.ps1
```

## 資料、模型來源與版本

| 資料／模型 | 來源與版本依據 | 使用範圍 |
|---|---|---|
| 臺中路邊 | [政府資料集 158166](https://data.gov.tw/dataset/158166)，SQLite 觀測時間與 payload SHA-256 識別快照 | 路段聚合、一般車格抵達預測與滿位風險 |
| 臺中路外 | [政府資料集 83931](https://data.gov.tw/dataset/83931)，端點見 `config/taichung_sources.json` | 保留原始 RGB 燈號，無精確空位數或抵達預測 |
| 費率 | [路外官方費率](https://data.gov.tw/dataset/116052)與 `config/taichung_fee_catalog.json` | 路外配對 732 場，626 場可解析汽車時租。路邊一般汽車每小時 20 元為估算基準，實際依現場告示 |
| 臺中模型 | [訓練紀錄](final/evidence/taichung_training_report.json)與 `final/deployment/model/portable_model.json` | 獨立訓練，來源更新時間仍無法查證 |
| 新北歷史 | 本地月 ZIP；363 個有效 JSONL、61,550,068 筆；分桶資料時間範圍為 2025-05-02 15:30 至 2026-11-02 23:30（Asia/Taipei）；inventory／manifest 雜湊追溯 | 歷史比較，不外推臺中 |
| Phase 2 四個模型 | `models/new_taipei/phase2/`；registry 記錄 RF／HGB 各兩個 horizon 的 SHA-256；入口 `tools/phase2_pipeline.py` | 離線比較；`predict.py` 先驗證雜湊 |
| 舊外來模型 | `models/new_taipei/model.joblib`，來源與訓練版本未驗證 | 保持 UNVERIFIED，不載入、不計入比較 |
| Birmingham | `data/historical/parking_birmingham/dataset.csv` 與 `data/uci_quality_report.json` | Proposal 資料品質原型，不代表臺中／新北效果 |

## 新北結果與限制

以下是**原版 Phase 2 實驗**兩個預測時距的合併結果，共 9,178,935 筆可配對測試樣本。30／60 分鐘指 30 分鐘時間桶向後 1／2 桶，桶內取最後有效觀測。此定義不保證從任意查詢時間起算正好 30／60 分鐘。

| 方法 | MAE | RMSE |
|---|---:|---:|
| Persistence | **0.326757** | 1.295137 |
| Random Forest | 0.402669 | **1.257068** |
| HistGradientBoosting | 0.537539 | 2.128264 |
| Historical Mean | 2.574218 | 6.863792 |
| Historical Median | 2.609080 | 8.614173 |

原版結果見 [new_taipei_metrics.csv](final/evidence/new_taipei_metrics.csv)。Persistence 整體 MAE 最低，RF 的整體 RMSE 最低。兩者在不同指標下各有優勢。

- 原版依全域時間順序切分 60／20／20，驗證集未用於訓練或調參。稽核發現 4,966 筆訓練、5,047 筆驗證標籤越過各自邊界，未發現測試資料洩漏。
- [後續重訓](final/evidence/new_taipei_purged_training.json)排除上述標籤，每個時距抽取 50 萬筆訓練、10 萬筆驗證，並在完整測試集評估。兩個時距均由驗證集選出 Persistence。上表保留原版數值。
- Test 規則網格有效觀測率只有 54.26%；評估又要求未來桶有觀測，有 missingness selection bias。30／60 分鐘測試列零變化比例為 85.35%／80.75%。
- `202511` 空月、`202512` 損壞、`202608` 缺失均保留缺值，不補零、不造資料。

臺中模型的校準、歷史查詢與可用範圍見 [DESIGN.md](DESIGN.md)。臺中抵達後有位的觀測結果無法代表駕駛實際停入率或線上服務保證。
