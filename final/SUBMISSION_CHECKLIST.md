# ParkLens 期末交付清單（2026-12-20 V2 同步版）

[iLearning 期末作業](https://lms2020.nchu.edu.tw/course/homework/77283) **2026-12-26（六）23:59 截止，不接受遲交，占 15%**。第 7 組無須再次上台報告，僅需上傳最終交付物。

**2026-12-20 實測**：通過 **Python `unittest` 75/75、前端 `Vitest` 11/11（合計 86 項全過）**、TypeScript 型別檢查與 Vite 正式建置。固定資料統計截止維持 `2026-12-05 13:21`（Asia/Taipei）。

## 現有產物與驗證結果

| 項目 | 交付位置／證據 | 2026-12-20 驗證結果 |
|---|---|---|
| Conference draft | [PDF](paper/ParkLens_Conference_Draft.pdf)／[DOCX](paper/ParkLens_Conference_Draft.docx) | ✅ V2 **3 頁**英文雙欄 IEEE 版（Table I–IV、Fig. 1–2、11 筆文獻），視覺檢查與匿名檢查通過 |
| DIC3 專案解析 | [PDF](report/ParkLens_DIC3_Report.pdf)／[DOCX](report/ParkLens_DIC3_Report.docx) | ✅ V2 **8 頁**繁中版（A–F、H1–H3、5 篇文獻、5 cores／3 trade-offs／10 details、4 張圖），視覺檢查與匿名檢查通過 |
| Final PPT（`< 20 頁`） | 公開匿名版：[智慧停車AI_Agent_期末報告.pptx](presentation/deliverables/智慧停車AI_Agent_期末報告.pptx)｜課堂繳交版：`presentation/現場報告/ParkLens_第7組_A2Z重整版.pptx`（gitignored） | ✅ **18 頁 2020 A–Z SOP**，已補齊 12/16 4 項回應並逐頁檢核；公開版通過 `verify_no_names()` |
| Infographic | [PDF](infographic/ParkLens_Infographic.pdf)／[PNG](infographic/ParkLens_Infographic.png) | ✅ V2 A3 橫式向量海報（雙城數據、POC 邊界與 Purged 複驗），視覺檢查通過 |
| Final Video（`< 10 min`） | [https://youtu.be/0dPewN87POY](https://youtu.be/0dPewN87POY)（[MP4](video/ParkLens_Final_Presentation.mp4)／[SRT](video/ParkLens_Final_Presentation.srt)／[驗證](video/VIDEO_VALIDATION.md)） | ✅ **已上傳 YouTube（不公開，8:10）**、標題／說明／18 章節／中文（台灣）皆完成；待至「字幕」頁手動補傳 `.srt` |
| 交接文件 | [README.md](../README.md)、[DESIGN.md](../DESIGN.md)、[HANDOVER.md](HANDOVER.md) | ✅ 已全面同步 V2 一鍵停車、單題追問、隱性回饋、POC Connector、PDCA 閉環與 Know-How 封裝 |
| 開發紀錄 | [12/05 對話匯出](logs/20261205_Codex對話匯出.md)＋[12/20 V2 改版摘要](logs/20261220_V2改版開發摘要.md)＋[索引](logs/開發紀錄彙整.md) | ✅ 已補齊 12/16–12/20 改版歷程與匿名檢查 |
| 繳交貼文草稿 | [SUBMISSION_TEXT.txt](SUBMISSION_TEXT.txt) | ✅ 已更新為 V2 版本並寫入新版 YouTube 連結 `https://youtu.be/0dPewN87POY` |
| 舊版 12/05 歸檔套件 | `deployment/release/`、[VALIDATION.md](VALIDATION.md) | 保留供歷史追溯（含 12/05 53+2 tests 與 8 個固定 replay 案例，不作為本次 V2 主附件） |

## 發布與提交進度

| 項目 | 2026-12-20 狀態 | 下一步 |
|---|---|---|
| GitHub | 遠端 `main` 停在 `60aad9f`；本機 V2 已備妥待推播 | 檢查排除 `現場報告/` 與大檔後 commit & push |
| 對外 Demo site | [Render](https://parklens-final-demo.onrender.com/) 目前仍為舊版 | Push `main` 後確認自動建置並顯示 V2 一鍵停車介面 |
| YouTube | ✅ 已發布新版不公開影片（8:10）：[https://youtu.be/0dPewN87POY](https://youtu.be/0dPewN87POY)（舊片 `J015CCX04pM` 已取代） | 建議至 YouTube Studio 補傳 `ParkLens_Final_Presentation.srt` 字幕並以無痕視窗試播 |
| iLearning | **尚未繳交** | 2026-12-26 23:59 前由第 7 組組長送出並複查附件與網址 |

## 誠實 POC 邊界

- 臺中連續觀測未滿 8 週且缺官方來源更新時間戳（`UNVERIFIED`），明確維持 `production_go = false`。
- Top-k 有位率（+30m `96.28%`）代表抵達後 0–10 分鐘路段觀測有位，無法證明駕駛實際停入。
- 隱性回饋滿意度閉環已完成本機匿名功能與模擬驗證，真實駕駛長期線上 A/B 實驗列為 Future Work。
- 擷取層 POC 採限速受控輪詢保護政府 REST 來源，已由可抽換 Connector 預留商轉 Push / MQTT 擴充介面。
