# V2 期末專題影片驗證紀錄（2026-12-20）

新版影片已完成重製，長度 **08:09（489.723 秒）**，嚴格符合課程「小於 10 分鐘（`<10 min`）」規範，全面取代 12/05 舊版 19:01 超時影片。

> [!NOTE]
> **已上傳至 YouTube（不公開，顯示片長 `8:10`）**：[https://youtu.be/0dPewN87POY](https://youtu.be/0dPewN87POY)（影片 ID：`0dPewN87POY`，已同步寫入 `final/SUBMISSION_TEXT.txt` 與 `final/evidence/youtube_publication.json`）。影片處理與檢查皆無問題；**中文字幕尚未上傳**，建議至 YouTube Studio 該影片「字幕」頁手動上傳 [ParkLens_Final_Presentation.srt](ParkLens_Final_Presentation.srt)（選「含時間軸」）並點發布。

## 新版影片規格（`ffprobe` 實測）

- 檔案：[ParkLens_Final_Presentation.mp4](ParkLens_Final_Presentation.mp4)
- 版本：`v2-a2z-18slides-20261220`（對應匿名公開版 18 頁 A–Z 簡報）
- 長度：**08:09（`489.723220` 秒）**，低於 10 分鐘上限（安全緩衝 `110.3` 秒）
- 檔案大小：`12,105,667` bytes（約 11.5 MiB）
- SHA-256：`914f30f3f807ece9ddd2ca6f0d7b47b513ddd8ba319354f219abd53193ee5473`
- 視訊軌：`h264`, `1280×720`, `yuv420p`, `10 fps`, `crf 20`（Lanczos 縮放）
- 音訊軌：`aac`, `44100 Hz`, 立體聲（2 ch）, `128k`
- 字幕軌：`mov_text`（`zho` 繁體中文可開關內嵌字幕），同步輸出外掛 [ParkLens_Final_Presentation.srt](ParkLens_Final_Presentation.srt)（`153` 段）
- 語音引擎：`edge-tts (zh-TW-HsiaoChenNeural, rate=+6%)`
- 字幕對齊說明：依各頁實測音訊時長與句長比例切分，非逐字強制對齊。

## 內容涵蓋與章節（18 頁）

| 時間 | 頁碼 | 章節標題 |
| --- | ---: | --- |
| `00:00` | 1 | ParkLens｜智慧停車 AI Agent |
| `00:25` | 2 | 研究動機與三大真實痛點 |
| `00:52` | 3 | 研究缺口、三大貢獻與導覽 |
| `01:19` | 4 | 相關研究比較 |
| `01:45` | 5 | SWOT 歸納與 POC 定位 |
| `02:11` | 6 | 五大編號模組與雙層閉環 |
| `02:37` | 7 | 決策流程與核心演算法 |
| `03:04` | 8 | 一鍵停車與極簡追問前後對比 |
| `03:31` | 9 | 透過隱性回饋了解模型滿意度 |
| `03:58` | 10 | 資料稽核與風險校準模型 |
| `04:28` | 11 | 端到端實例與 Live Demo 動線 |
| `04:56` | 12 | 雙城實驗設計與評估指標 |
| `05:23` | 13 | 實驗一：臺中 Top-1 抵達有位率 |
| `05:52` | 14 | 實驗二：故障消融與 V2 驗收 |
| `06:19` | 15 | 實驗三：新北 6,155 萬筆基準 |
| `06:47` | 16 | 實驗四：隱性回饋原型驗證 |
| `07:16` | 17 | 結論、限制與演進路徑 |
| `07:45` | 18 | 專案交付與 Know-How 封裝 |

## 驗證與隱私檢查

- **隱私檢查**：畫格來源為匿名公開版 `final/presentation/deliverables/智慧停車AI_Agent_期末報告.pptx`（非 `現場報告/`）；建置腳本 [build_final_video.py](../../tools/build_final_video.py) 對 `narration.json`、`.srt` 與 `YouTube上傳說明.txt` 皆已通過組員姓名攔截檢查。
- **抽幀視覺檢查**：已抽取並目視確認 [v2_check_01_intro.png](qa/v2_check_01_intro.png)（00:00:05 封面）、[v2_check_02_slide08.png](qa/v2_check_02_slide08.png)（00:03:18 前後對比）與 [v2_check_03_slide18.png](qa/v2_check_03_slide18.png)（00:07:55 交付與文獻），畫面清晰、比例正確、無黑屏或裁切。
- **誠實邊界**：資料統計截止 2026-12-05（Asia/Taipei），系統與文件修訂日期 2026-12-20。本片未串接 12/05 舊 UI 錄影；臺中明確維持 `production_go = false`，隱性回饋維持原型／模擬驗證標示。

## 舊版歸檔註記

- 2026-12-05 舊版影片（19:01.223，24 頁＋4 段舊 UI 錄影，SHA-256 `20b1bb3a...`）曾上傳至 `https://youtu.be/J015CCX04pM`（紀錄保留於 `final/evidence/youtube_publication.json`）；因超出 10 分鐘上限且畫面為舊版表單式 UI，期末上傳請改用本 V2 新版 MP4。
