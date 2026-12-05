# ParkLens 期末交付包

本次範圍：**臺中資訊型 Agent／GIS＋新北分桶歷史預測比較**。資料固定截止 **2026-12-05 13:21（Asia/Taipei）**；臺中 prediction 保持 `DISABLED`，不等待八週資料，不將新北結果外推臺中。

## 成果入口與實際狀態

| 成果 | 入口 | 狀態 |
|---|---|---|
| Conference-style draft | [PDF](paper/ParkLens_Conference_Draft.pdf)／[DOCX](paper/ParkLens_Conference_Draft.docx) | **完成：4 頁，逐頁檢查通過** |
| DIC3 解析 | [PDF](report/ParkLens_DIC3_Report.pdf)／[DOCX](report/ParkLens_DIC3_Report.docx) | **完成：10 頁，逐頁檢查通過** |
| 期末 PPT | [PPTX](presentation/deliverables/智慧停車AI_Agent_期末報告.pptx) | **完成：24 頁；OOXML、artifact 與全部 PNG 檢查通過** |
| Infograph | [PDF](infographic/ParkLens_Infographic.pdf)／[PNG](infographic/ParkLens_Infographic.png) | **完成：A3 橫式一頁，視覺與數值檢查通過** |
| 口試與 Demo 流程 | [ORAL_DEFENSE.md](ORAL_DEFENSE.md) | **完成：十題問答＋三分鐘流程** |
| 當次系統驗證 | [VALIDATION.md](VALIDATION.md)／[evidence](evidence/) | **完成：53 Python、2 前端、build、8 replay 符合預期** |
| 本機展示交付包 | [Source ZIP](deployment/release/ParkLens_Final_Source_20261205.zip)／[Snapshots ZIP](deployment/release/ParkLens_Frozen_Snapshots_20261205.zip)／[啟動說明](deployment/README.md) | **乾淨解壓與全新 Windows Python 3.11 runtime 安裝／HTTP 驗證通過**；只有兩筆來源觀測 |
| 簡報＋Demo 影片 | [MP4](video/ParkLens_Final_Presentation.mp4)／[SRT](video/ParkLens_Final_Presentation.srt)／[驗證](video/VIDEO_VALIDATION.md) | **完成：19:01.223、24.65 MB**；24 頁＋4 段真實 Demo，全片解碼／字幕／抽幀通過 |
| 開發紀錄 | [本次對話匯出](logs/20261205_Codex對話匯出.md)／[來源範圍彙整](logs/開發紀錄彙整.md) | **完成：27 則真實 user／assistant 訊息**；不含工具推理或未取得聊天 |
| 實驗權重交接 | [Experiment ZIP](deployment/release/ParkLens_Experiment_Artifacts_20261205.zip)／[交接說明](EXPERIMENT_HANDOVER.md) | **完成**；四權重 registry、全部 ZIP 成員、manifest 與 checksum 通過；不含全量重訓資料 |

新成果集中 `final/`；程式與既有大型資料保留原位置。Source ZIP 是固定快照展示包，**不是全量訓練資料包**。全新隔離 venv 的展示 runtime 安裝、`pip check` 與 HTTP/replay 已通過；33 個 runtime 檔案與實測包雜湊一致，見 [驗證 JSON](deployment/fresh_environment_validation.json)／[說明](deployment/FRESH_ENVIRONMENT_VALIDATION.md)。此結果不包含全量訓練依賴重新安裝或重訓，本機 Docker engine 未測；Render 平台 Docker 建置與部署已另行通過。

影片 Demo 自 16:35.300 起；字幕採逐句近似時間，非逐字對齊。Trace 只顯示標題與第一步頂端，完整步驟由網站查看；未全片人工聽審，不將技術與抽幀檢查擴稱為完整人工影音審查。

## 交付與發布

[SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) 是完整狀態清單；[HANDOVER.md](HANDOVER.md) 說明 source／data／run／test；[主 README](../README.md) 與 [DESIGN](../DESIGN.md) 保存安裝與實作契約。

[SUBMISSION_TEXT.txt](SUBMISSION_TEXT.txt) 已備妥作為平台貼上草稿，仍有對外連結待補，不代表已提交。

GitHub 的**首批期末成果已推送並驗證（`6cc065e`）**；使用現有公開 `main`，已依 Source manifest 白名單推送，未公開模型、完整 raw、logs 或影片。上述相關連結仍是本機交付入口，不代表公開 Repository 含有檔案。後續狀態見 [PUBLICATION_STATUS.md](PUBLICATION_STATUS.md)。

**[Render 免費公開 Demo](https://parklens-final-demo.onrender.com/) 已部署並驗證**，新加坡 Docker、部署版本 `5f92cd7`；[公開驗證](deployment/render_public_validation.json) 的 HTTP／replay 通過，prediction 保持 `DISABLED`。[YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。iLearning 已能進入作業頁，目前繳交按鈕停用，須由第 7 組組長繳交，尚未提交。

目標 **12/16 前完成**，第 7 組 12/16 第三順位報告；課程最終期限 **12/26、不接受遲交、占 15%**。Final Handover 規格為 >20 頁 PPT、>10 分鐘影片；**24 頁 PPT 與 19:01.223 影片均已達數量門檻**。
