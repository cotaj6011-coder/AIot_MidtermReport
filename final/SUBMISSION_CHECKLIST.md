# ParkLens 期末交付清單

更新日期：2026-12-05；資料固定截止 13:21（Asia/Taipei）。內部完成目標 **12/16 前**；第 7 組 12/16 第三順位報告；課程截止 **12/26、不接受遲交、占 15%**。

**完成**須有產物與驗證；**製作／待驗證**保留實際未完成步驟；**發布／提交**另列授權與帳號條件。期中 Proposal 不是期末完成證據，產物完成也不等於已上傳。

## 已完成且有證據

| 項目 | 交付位置／證據 | 已驗證結果 |
|---|---|---|
| Conference draft | [PDF](paper/ParkLens_Conference_Draft.pdf)／[DOCX](paper/ParkLens_Conference_Draft.docx) | **4 頁，逐頁檢查通過** |
| DIC3 專案解析 | [PDF](report/ParkLens_DIC3_Report.pdf)／[DOCX](report/ParkLens_DIC3_Report.docx) | **10 頁，逐頁檢查通過**；A-F、5 cores／3 trade-offs／10 details |
| PPT | [智慧停車AI_Agent_期末報告.pptx](presentation/deliverables/智慧停車AI_Agent_期末報告.pptx) | **24 頁**；OOXML、artifact、全部頁面 PNG 檢查通過 |
| Infograph | [PDF](infographic/ParkLens_Infographic.pdf)／[PNG](infographic/ParkLens_Infographic.png) | **A3 橫式一頁**；中文、數值與視覺通過 |
| 簡報＋Demo 影片 | [MP4](video/ParkLens_Final_Presentation.mp4)／[SRT](video/ParkLens_Final_Presentation.srt)／[驗證](video/VIDEO_VALIDATION.md) | **19:01.223、24.65 MB**；24 頁＋4 段真實 Demo；全片解碼、287 段字幕與 28 段抽幀通過 |
| 口試與 Demo | [ORAL_DEFENSE.md](ORAL_DEFENSE.md) | **十題與三分鐘流程**；實際 UI／API 條件分開 |
| README／DESIGN／交接 | 根目錄文件、[HANDOVER.md](HANDOVER.md) | 安裝、資料、source／run／test 與限制已整理 |
| 當次 Python／前端／build | [VALIDATION.md](VALIDATION.md)、`evidence/` | **53／53 Python、2／2 前端、build 通過** |
| 固定 API replay | `evidence/replay_summary.csv` | **8 個情境符合預期**，包含拒絕，不等於 8 次成功推薦 |
| 本機服務 | `evidence/local_service_health.json` | HTTP 200、database `ok`、prediction `DISABLED` |
| Source／Snapshots ZIP | [Source](deployment/release/ParkLens_Final_Source_20261205.zip)／[Snapshots](deployment/release/ParkLens_Frozen_Snapshots_20261205.zip) | **乾淨解壓 HTTP 驗證通過**；兩筆觀測、無新擷取 |
| 全新展示 runtime 安裝 | [驗證 JSON](deployment/fresh_environment_validation.json)／[說明](deployment/FRESH_ENVIRONMENT_VALIDATION.md) | **通過**；Windows Python 3.11.9 隔離 venv、PyPI 安裝、`pip check`、HTTP/replay；33 個 runtime 檔案雜湊一致 |
| 實驗權重交接 | [Experiment ZIP](deployment/release/ParkLens_Experiment_Artifacts_20261205.zip)／[EXPERIMENT_HANDOVER.md](EXPERIMENT_HANDOVER.md) | **四權重 registry、全部 ZIP 成員雜湊／大小、內外 manifest 與 checksum 通過**；不含全量重訓資料 |
| 對話／開發紀錄 | [本次對話匯出](logs/20261205_Codex對話匯出.md)／[來源範圍彙整](logs/開發紀錄彙整.md) | **完成：27 則實際 user／assistant 訊息**；來源與截止範圍明確，不含工具推理或未取得聊天 |
| 既有系統／模型 | Agent／GIS、觀測保存、備份、四個本機權重與五方法結果 | 已實作；四個 Windows 工作另有 2026-11-12 歷史實證 |

## 製作中或尚待驗證

| 項目 | 位置／下一步 | 狀態與界線 |
|---|---|---|
| 完整歷史資料移交 | 新北月檔／Parquet、臺中累積 SQLite／raw | 本機已存在；接收者取得位置與權限尚待完成 |
| 本機 Docker engine | `deployment/Dockerfile`、`compose.yaml` | **本機未測**；沒有 Docker／Podman 引擎。Render 平台 Docker 建置已另行通過 |
| Windows 完整恢復行為 | 真正睡眠、重開機、missed-start recovery | 尚無完整實證，不以設定值代替結果 |
| 平台貼上草稿 | [SUBMISSION_TEXT.txt](SUBMISSION_TEXT.txt) | GitHub／Demo／YouTube 連結已填；須由第 7 組組長提交，不是提交紀錄 |

## 發布／提交進度

| 項目 | 實際缺口 | 完成條件 |
|---|---|---|
| GitHub | **首批期末成果已推送並驗證（`6cc065e`）**；現有公開 `main` | 已依 Source manifest 白名單推送，未公開模型、完整 raw、logs 或影片；後續見 [PUBLICATION_STATUS.md](PUBLICATION_STATUS.md) |
| 對外 Demo site | **[Render 免費公開 Demo](https://parklens-final-demo.onrender.com/) 已部署／驗證**；新加坡 Docker、版本 `5f92cd7` | [外部 HTTP／replay 證據](deployment/render_public_validation.json)，prediction `DISABLED`，遠端刷新 403 |
| YouTube | [YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。 | 已完成；將正式連結提供給組長繳交 |
| iLearning | 作業頁已可讀，但「交作業」按鈕停用；**尚未提交** | 頁面明示只有組長能繳交，須由第 7 組組長填入連結與附件並保存提交紀錄 |

帳號操作不一律要求使用者親自完成；依明確授權、可用帳號與實際執行條件處理。未取得成功紀錄前不標為已發布／已繳交。

## 保留的成果界線

臺中 prediction 保持 `DISABLED`。新北 Persistence MAE 最佳，validation 未參與 fit／調參，split label 邊界與 missingness 未因期末整理被修復。八週歷史、臺中生產預測、arrival Ground Truth、滿位校準、Top-k 改善與 SLA 不列為此次資訊型交付前提，也未宣稱完成。

全新安裝驗證只涵蓋固定快照展示 runtime，沒有重新安裝全量訓練依賴或重訓，不外推為本機 Docker 或其他作業系統通過；Render 平台 Docker 建置與公開部署已有獨立驗證。

影片字幕採逐句近似時間，非逐字對齊；Trace 畫面僅標題與第一步頂端可視。音訊通過完整解碼與音量量測，未全片人工聽審；詳細驗證範圍不得省略為「所有影音內容均已人工審查」。
