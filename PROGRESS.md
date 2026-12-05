# ParkLens 期末交付進度

更新日期：2026-12-05；資料截止 **2026-12-05 13:21（Asia/Taipei）**。目標 **12/16 前完成**；第 7 組 12/16 第三順位報告；12/26 為最終繳交截止。範圍是臺中資訊型 Agent／GIS＋新北分桶歷史預測比較，不等待八週臺中歷史。

## 已完成並驗證

- 臺中 Agent／GIS、受限更新、observation／payload 分離、SQLite 備份與監控已實作。四個 Windows 工作有 2026-11-12 安裝、啟用、正常觸發與服務停止／恢復實證；不再標為尚未建立。
- 新北既有 61,550,068 筆有效原始列、51,205,980 列規則網格、43,384,609 筆監督式樣本、四個 RF／HGB 權重與五方法比較。共同 test 9,178,935 筆，Persistence MAE 0.326757 最佳。
- **當次測試：53／53 Python、2／2 前端、production build 通過；8 個固定 replay 情境符合預期。** 本機 health HTTP 200、database `ok`、prediction `DISABLED`；見 [VALIDATION](final/VALIDATION.md)。
- **Conference draft：4 頁 DOCX／PDF**，逐頁檢查通過。
- **DIC3 解析：10 頁 DOCX／PDF**，A-F、5 cores／3 trade-offs／10 details、實作與限制已對齊，逐頁檢查通過。
- **PPT：24 頁**，OOXML、artifact render 與全部頁面 PNG 檢查通過。
- **Infograph：A3 橫式一頁 PDF／PNG**，中文字型、數值與視覺檢查通過。
- **影片：19:01.223（24.65 MB）**，24 頁簡報＋4 段真實 Demo，16:35.300 起進入操作錄影；11,412 影格全片解碼、287 段字幕與 28 段抽幀檢查通過。字幕逐句近似、Trace 僅部分可視、未全片人工聽審，見 [VIDEO_VALIDATION](final/video/VIDEO_VALIDATION.md)。
- **口試：十題問答與三分鐘 Demo**，已對齊 DIC3 十項細節及固定 replay；見 [ORAL_DEFENSE](final/ORAL_DEFENSE.md)。
- **Source／Snapshots ZIP**：乾淨解壓服務驗證通過；另於全新隔離 Windows Python 3.11.9 venv 安裝展示 runtime，安裝／`pip check`／health／首頁／JS／路邊 replay 通過，查詢前後仍為兩筆觀測且未擷取。33 個 runtime 檔案與實測包雜湊一致，見 [fresh_environment_validation.json](final/deployment/fresh_environment_validation.json) 與 [說明](final/deployment/FRESH_ENVIRONMENT_VALIDATION.md)。
- **Experiment Artifacts ZIP**：四個模型 registry 雜湊、全部成員大小／雜湊、內外 manifest 與外部 checksum 通過；[實驗交接說明](final/EXPERIMENT_HANDOVER.md) 已完成，不含全量重訓資料。
- **開發紀錄**：[本次 user／assistant 對話匯出](final/logs/20261205_Codex對話匯出.md) 與 [來源範圍彙整](final/logs/開發紀錄彙整.md) 已完成；不含工具推理，不冒充完整跨工具聊天。
- README／DESIGN／PROGRESS、交付索引與 source／data／run／test 交接已更新。

## 尚在完成與外部交付

| 項目 | 現況 |
|---|---|
| 全量歷史交接 | 獨立權重包已完成；完整原始歷史／Parquet 的接收位置與取得權限仍未完成 |
| GitHub | **首批期末成果已推送並驗證（`6cc065e`）**；現有公開 `main`，已依 Source manifest 白名單推送，未公開模型、完整 raw、logs 或影片；後續見 [PUBLICATION_STATUS](final/PUBLICATION_STATUS.md) |
| 對外 Demo | **[Render 免費公開 Demo](https://parklens-final-demo.onrender.com/) 已部署並驗證**；新加坡 Docker、部署版本 `5f92cd7`，HTTP／replay 通過，prediction `DISABLED`；[證據](final/deployment/render_public_validation.json) |
| YouTube | [YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。 |
| iLearning | 作業頁已可讀；目前「交作業」按鈕停用，頁面明示小組作業只能由組長繳交。須由第 7 組組長操作，**尚未提交** |

各檔案路徑與狀態以 [交付清單](final/SUBMISSION_CHECKLIST.md) 為準。檔案完成、遠端發布與課程提交分別判定，不將 Proposal 直接算成期末完成。

## 持續揭露的限制

- 30／60 分鐘是 30 分鐘分桶後 1／2 桶，不是任意即時時刻的精確 horizon。
- 保留 validation 未用 fit／調參；4,966／5,047 筆 train／validation label 越界，未 purge／重訓。
- Test 網格有效觀測率 54.26%，比較限於未來可配對；缺月不補造。
- 臺中 prediction 保持 `DISABLED`；source freshness 未驗證；路外 RGB 不是精確空格。
- 路外每日擷取與共同 30 分鐘 stale 門檻有既有限制；8 replay 符合預期包含拒絕，不代表 8 次成功推薦。
- 八週門檻屬生產驗收；真正睡眠／重開機／missed-start recovery 與端到端 SLA 未宣稱通過；公開展示服務已另行部署及驗證。
- 全新展示 runtime 安裝已通過；驗證不包含全量訓練依賴重裝／重訓，本機 Docker engine 未測；Render 平台 Docker 建置與部署已通過，全量歷史資料移交仍有缺口。

## 歷史證據

`proposal/`、`DATA_INTEGRATION_REPORT.md`、`PHASE2_REPORT.md`、`PHASE2_5_REPORT.md`、`PHASE3_REPORT.md`、`PHASE4_REPORT.md`、`PHASE4_5_REPORT.md`、`PHASE4_6_REPORT.md`、`SCHEDULER_VERIFICATION.md` 保留當時記錄。最新交付與驗證集中 `final/`；舊文件的 Planned、未啟用等狀態由後續實證取代。
