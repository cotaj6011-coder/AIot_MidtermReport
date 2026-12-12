# ParkLens：臺中資訊型 Agent／GIS 與新北分桶歷史預測比較

本專案包含臺中停車 Agent／GIS 與獨立的新北歷史預測比較。**2026-12-05 功能更新已完成並同步至公開 GitHub `main` 與 Render 部署流程：臺中 +30／+60 分鐘研究預測、校準滿位風險、預算／車種／特殊車格／步行路線及評估流程。** 臺中使用獨立訓練的輕量純 JSON 模型（`final/deployment/model/portable_model.json`，約 200 KB），沒有套用新北權重；資料條件尚未達 production Go，標示 `EXPERIMENTAL`。完整新增功能、重訓數據及限制見 [本次完成紀錄](final/IMPLEMENTATION_COMPLETION.md)，待辦追蹤見 [FINAL_TODO.md](FINAL_TODO.md)。

目前已發布之 YouTube 影片、Conference Draft 論文、DIC3 報告與 24 頁 PPT 仍描述前一版（`prediction DISABLED`）；待同步更新後再統一繳交。本次程式碼通過 65 Python、3 前端測試與正式建置。

期末交付目標為 **2026-12-16 前完成**；第 7 組口頭報告為 12/16 第三順位，課程最終繳交截止為 12/26、不接受遲交、占 15%。本次使用既有資料與成果，不以蒐滿八週臺中歷史為交付前提。原八週與 coverage 門檻仍屬生產預測驗收，不代表已通過。

## 成果與交付入口

| 項目 | 現有證據與界線 |
|---|---|
| 臺中資訊型 Agent | 動態選擇路邊／路外工具、品質閘門、retry/replan、HITL、排序分解與 Trace 已實作 |
| GIS 網站 | FastAPI＋React／TypeScript／Leaflet 已完成本機展示；含地圖、候選、品質與營運狀態 |
| 更新與排程 | 有受限更新、observations、去重 raw、SQLite 備份及四個 Windows 工作；2026-11-12 曾實際啟用驗證，今日狀態應另查 |
| 新北實驗 | 四個 RF／HGB 權重、五方法結果與獨立 [實驗交接包](final/EXPERIMENT_HANDOVER.md) 已完成雜湊驗證；不含全量重訓資料，僅為有條件可信的離線比較 |
| 論文／DIC3 | Conference draft 4 頁、DIC3 解析 10 頁，DOCX／PDF 已產出並逐頁檢查通過 |
| 簡報／資訊圖表／口試 | PPT 24 頁、A3 單頁 PDF／PNG、十題口試與三分鐘 Demo 流程已完成；見 [final/](final/README.md) |
| 當次重驗／展示包 | 53 Python、2 前端 tests、build、8 個 replay 均符合預期；Source ZIP 乾淨解壓與全新 Windows Python 3.11 runtime 安裝／HTTP 驗證通過 |
| 影片／紀錄 | [影片](final/video/ParkLens_Final_Presentation.mp4) **19:01.223**，24 頁＋4 段真實 Demo，全片解碼、字幕與抽幀驗證通過；[本次對話](final/logs/20261205_Codex對話匯出.md) 與 [紀錄彙整](final/logs/開發紀錄彙整.md) 已完成 |
| GitHub／Demo | [既有 Repository](https://github.com/cotaj6011-coder/AIot_MidtermReport) `main` 已納入 2026-12-05 完整功能更新與輕量臺中 `portable_model.json`，並連動部署至 [Render 免費公開 Demo](https://parklens-final-demo.onrender.com/)；YouTube 不公開影片為 https://youtu.be/J015CCX04pM（前版 19:01，待精簡更新） |

[DESIGN.md](DESIGN.md) 說明目前實作；[PROGRESS.md](PROGRESS.md) 記錄交付狀態；[FINAL_TODO.md](FINAL_TODO.md) 整理 12/16 報告與 12/26 繳交待辦；[final/HANDOVER.md](final/HANDOVER.md) 提供移機與驗收清單。`proposal/` 與 `PHASE*_REPORT.md` 保留歷史內容，其中舊版 Planned／當時測試數不代表目前狀態。

公開 GitHub 已納入核心程式碼、設定、測試、建置前端、官方兩來源固定快照與 200 KB 臺中 `portable_model.json`；大型新北／訓練模型權重（`models/`）、完整 raw、logs 與影片未公開推送。此文件中的相關產物連結是本機交付入口，不代表公開 Repository 含有這些檔案。

影片驗證範圍見 [VIDEO_VALIDATION.md](final/video/VIDEO_VALIDATION.md)：Demo 於 16:35.300 起；287 段字幕採逐句近似時間，非逐字對齊。Trace 畫面只顯示標題與第一步頂端，未宣稱完整呈現所有步驟；音訊已完整解碼與量測，未全片人工聽審。

## 交付包快速重播

GitHub 訪客可使用 **Code → Download ZIP** 取得新副本，解壓並進入專案根目錄後，直接依 [部署說明第 2 步](final/deployment/README.md) 建立 venv、安裝 runtime、啟動 Demo；公開副本已含 `demo_data` 與 `dist`，不必另取得下列內部 Source ZIP。

[Source ZIP](final/deployment/release/ParkLens_Final_Source_20261205.zip) 已附前端建置檔與兩來源固定快照；[Snapshots ZIP](final/deployment/release/ParkLens_Frozen_Snapshots_20261205.zip) 可獨立檢查資料。依 [部署說明](final/deployment/README.md) 解壓到新目錄再啟動，不在正式資料目錄執行展示初始化。此包只有兩筆來源觀測，不是全量訓練資料包。

本次除乾淨解壓驗證外，已在**全新、隔離的 Windows Python 3.11.9 venv** 從 PyPI 安裝展示 runtime，安裝與 `pip check` 通過；health、首頁、前端 JS 與路邊 replay 皆通過 HTTP 檢查。查詢前後 observation／payload／capture event 均維持兩筆，沒有新擷取；33 個 runtime 檔案與實測包雜湊一致。證據見 [fresh_environment_validation.json](final/deployment/fresh_environment_validation.json) 與 [驗證說明](final/deployment/FRESH_ENVIRONMENT_VALIDATION.md)。

這是**展示 runtime** 安裝驗證，不是全量訓練依賴重新安裝或重訓；本機 Docker engine 未測；Render 平台已完成 Docker 建置與部署，見 [公開驗證](final/deployment/render_public_validation.json)。[口試與三分鐘 Demo](final/ORAL_DEFENSE.md) 已對齊固定截止資料 **2026-12-05 13:21（Asia/Taipei）**。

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

Git 不包含大型歷史資料、SQLite、raw payload、模型權重與 `dist/`。只有原始碼的 checkout 不能直接視為可重現全部實驗。

### 臺中網站資料

本機已有 `data/taichung_capture/capture.sqlite3` 與 `raw/`。移機重播應取得可信資料交付包，將 SQLite 與它引用的 raw 檔案一起恢復到相同相對目錄；單獨複製 SQLite 不足以載入快照。服務運作時應使用一致性備份交付 SQLite。

全新、沒有快照的環境可由以下 one-shot 命令建立資料庫與兩個來源的第一筆觀測；它會連線官方 API，但不安裝或啟動排程。本次文件整理**未執行**此擷取。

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

以上是既有實驗的完整重建順序，會重建產物並重新訓練，**不是本次期末整理的必做步驟，也未於本次執行**。本次採用已存在的報告、Parquet 與四個權重；可信度限制見下文。網站不依賴新北資料或模型。

四個模型、registry、指標與小型處理報告已打包為 [Experiment Artifacts ZIP](final/deployment/release/ParkLens_Experiment_Artifacts_20261205.zip)，通過四權重與全部 ZIP 成員的雜湊／大小驗證；詳見 [EXPERIMENT_HANDOVER.md](final/EXPERIMENT_HANDOVER.md)。此包不含原始歷史、Parquet 或 SQLite，也未反序列化模型或重跑訓練。

## 網站啟動與 Demo

先建置前端；`npm ci` 已在安裝步驟完成：

```powershell
Push-Location web/frontend
npm.cmd run build
Pop-Location
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
```

開啟 <http://127.0.0.1:8000>；這是前景程序，`Ctrl+C` 停止。若既有排程服務已佔用 8000，直接使用該服務。既有 `tools/start_phase4_demo.ps1` 執行相同 Uvicorn 指令，並先確認 `dist/index.html` 存在。

展示既有資料時，選擇**離線快照重播**；它不觸發官方停車 API 更新。地圖圖磚與地名搜尋仍需網路。畫面應保留歷史警語、Observed／Estimated／Unknown 分類及 prediction disabled。切換目前資料模式或手動更新可能觸發受限擷取；擷取時間不等於來源更新時間。

不開網站也可重播 Agent；本次新增決策輸出集中於 `final/evidence/`：

```powershell
New-Item -ItemType Directory -Force final/evidence | Out-Null
python tools/run_taichung_agent.py --replay-at-snapshot --query-file examples/phase3_query_roadside.json --decision-log final/evidence/agent_replay_decisions.jsonl
```

查詢輸出為 stdout；決策 log 使用指定路徑。JSONL 目前被 `.gitignore` 排除，交付時需單獨確認有被打包。

## Tests 與驗證

```powershell
python tools/final_evidence.py python-tests
Push-Location web/frontend
npm.cmd test
npm.cmd run build
Pop-Location
```

2026-12-05 當次重驗：**53／53 Python tests、2／2 前端 tests、production build、8 個固定快照 replay 情境均符合預期**；本機 health 為 HTTP 200、database `ok`、prediction `DISABLED`。Python 命令使用原測試集，對正式 SQLite 採唯讀 guard，決策 log 寫入 `final/evidence/`。證據見 [VALIDATION.md](final/VALIDATION.md)。

8 個情境包含拒絕與無候選，不代表 8 次成功推薦。乾淨 Source ZIP 的 HTTP 驗證見 [deployment_validation.json](final/deployment/deployment_validation.json)，全新 runtime 安裝見 [fresh_environment_validation.json](final/deployment/fresh_environment_validation.json)。完整測試依賴的歷史資料與模型不全在小型展示包內；runtime 通過不代表全量重訓或本機 Docker 已測；公開 Demo 已另行驗證，課程提交尚未完成。

[YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。iLearning 繳交按鈕停用，須由第 7 組組長繳交，尚未提交。

排程為已實作的運維能力，非 Demo 啟動前提。只讀狀態命令如下；本次不安裝、不啟用排程：

```powershell
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/status_all.ps1
```

## 資料、模型來源與版本

| 資料／模型 | 來源與版本依據 | 使用範圍 |
|---|---|---|
| 臺中路邊 | [政府資料集 158166](https://data.gov.tw/dataset/158166)；端點在 `config/taichung_sources.json`；SQLite observation 時間與 payload SHA-256 識別快照 | 路格狀態聚合與資訊展示 |
| 臺中路外 | [政府資料集 83931](https://data.gov.tw/dataset/83931)；同樣保存 observation／SHA-256 | 原始 RGB 燈號，不轉精確空位 |
| 新北歷史 | 本地月 ZIP；363 個有效 JSONL、61,550,068 筆；分桶資料時間範圍為 2025-05-02 15:30 至 2026-11-02 23:30（Asia/Taipei）；inventory／manifest 雜湊追溯 | 歷史比較，不外推臺中 |
| Phase 2 四個模型 | `models/new_taipei/phase2/`；registry 記錄 RF／HGB 各兩個 horizon 的 SHA-256；入口 `tools/phase2_pipeline.py` | 離線比較；`predict.py` 先驗證雜湊 |
| 舊外來模型 | `models/new_taipei/model.joblib`，來源與訓練版本未驗證 | 保持 UNVERIFIED，不載入、不計入比較 |
| Birmingham | `data/historical/parking_birmingham/dataset.csv` 與 `data/uci_quality_report.json` | Proposal 資料品質原型，不代表臺中／新北效果 |

## 新北結果與限制

30／60 分鐘名稱指 **30 分鐘分桶後向後 1／2 桶**的目標；桶內取最後有效觀測。這不是相對任意即時查詢時刻的精確 +30／+60 分鐘承諾。共同 test 有 9,178,935 筆可配對樣本；以下合併兩個 horizon：

| 方法 | MAE | RMSE |
|---|---:|---:|
| Persistence | **0.326757** | 1.295137 |
| Random Forest | 0.402669 | **1.257068** |
| HistGradientBoosting | 0.537539 | 2.128264 |
| Historical Mean | 2.574218 | 6.863792 |
| Historical Median | 2.609080 | 8.614173 |

來源為 `processed/phase2/training_report.json` 與 `model_metrics.csv`。Persistence 整體 MAE 最佳；RF 僅整體 RMSE 較低，不宣稱 ML 全面改善，也不代表臺中 Agent 正在執行 Persistence 預測。

- 全域時間順序分割名義上為 60/20/20；保留的 validation split 未用於模型訓練或調參。
- 稽核發現 4,966 筆 train label、5,047 筆 validation label 越過各自名義邊界。train label 仍早於 test 約兩個月；稽核未發現 test leakage，但尚未 purge／重訓。
- Test 規則網格有效觀測率只有 54.26%；評估又要求未來桶有觀測，有 missingness selection bias。30／60 分鐘測試列零變化比例為 85.35%／80.75%。
- `202511` 空月、`202512` 損壞、`202608` 缺失均保留缺值，不補零、不造資料。
- 臺中來源更新時間無法驗證；Haversine 是估計直線距離，費率與路外精確車位等欄位保留 Unknown。未驗證抵達時可用量、Top-k 成效改善或線上 SLA。

完整設計見 [DESIGN.md](DESIGN.md)。期末論文與簡報使用上述口徑；歷史報告的「精確 +30／+60」應解讀為桶時間鍵匹配，不是即時服務保證。
