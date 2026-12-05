# 對外發布與提交紀錄

更新日期：2026-12-05。使用者已明確同意本次 GitHub 提交／推送，以及 Render 免費 Web Service 部署，不啟用付費功能。

| 項目 | 實際狀態與證據 |
|---|---|
| GitHub | **已推送並驗證**至既有公開 repository 的 `main`；首批期末成果為 `6cc065e`，已驗證發布版本：[5f92cd7](https://github.com/cotaj6011-coder/AIot_MidtermReport/commit/5f92cd77370094119fb088374b9638c1c1d2b4c8)，亦為本次 Render 部署版本。 |
| 公開內容 | 經白名單核對的程式、文件、測試、建置前端與官方兩來源固定快照；兩份 raw 快照在 Git index 的 SHA-256 與原證據相符。未推送完整歷史資料、模型權重、對話紀錄、影片及錄影暫存。 |
| Render | **[免費公開 Demo 已部署並驗證](https://parklens-final-demo.onrender.com/)**；Docker、新加坡，Dashboard Live，首次建置 1 分 1 秒。Service `srv-dc9sn2gu01pc73b7q57g`，部署 commit `5f92cd77370094119fb088374b9638c1c1d2b4c8`。 |
| YouTube | [YouTube 期末影片](https://youtu.be/J015CCX04pM)已發布為**不公開**；19:01，繁體中文字幕已發布，觀看頁實測可播放並顯示 720p。 |
| iLearning | [作業頁](https://lms2020.nchu.edu.tw/course/homework/77283) 已可讀，六項規格可見；目前「交作業」按鈕停用。頁面明示小組作業只有組長能繳交，須由第 7 組組長操作，**尚未提交**。 |

Render [公開驗證 JSON](deployment/render_public_validation.json)／[文字摘要](deployment/render_public_validation.txt)：health／首頁／JS 皆為 HTTP 200；API replay 回傳 5 個候選，prediction 為 `DISABLED`、沒有刷新、查詢前後觀測數未變；遠端刷新為 403。CUA 另確認 UI 查詢有 10 個候選及 11 步 Trace。固定快照展示不代表即時車位或未來可用性；UI／API 的 `bind_policy=localhost-only` 為既有硬編碼文字，不能作為公開查詢服務的網路存取限制證明。本機 Docker engine 仍未測，Render 平台建置成功另有實證。

YouTube 電話驗證後已重新上傳並完成發布。觀看頁顯示「不公開」、總長 19:01；實際播放進度由 0:00 前進至 0:07，字幕選單為中文（繁體），畫質顯示自動（720p）。此為播放抽查，不代表線上全片人工審聽。

發布狀態與文件產出分開記錄；GitHub、Render Demo 與 YouTube 已可交付，iLearning 尚無成功提交紀錄。
