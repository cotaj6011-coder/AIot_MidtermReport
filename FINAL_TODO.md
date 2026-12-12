# ParkLens 期末報告與實作待辦清單

> 建立日期：2026-12-12  
> 組別：第 7 組（組長：**楊季溍**｜組員：**劉長村**）  
> 盤點依據：本機專案與 Git 狀態、GitHub（`cotaj6011-coder/AIot_MidtermReport`）、Render Demo、iLearning 3.0 作業頁（`homework/77283`）、9/9–10/28 上課逐字稿。

---

## 零、關鍵時程與目前版本狀態

| 關鍵節點 | 時間／規則 | 目前狀態 |
|---|---|---|
| **現場上台報告** | **2026-12-16（三）第 3 順位** | 距離報告僅剩 **4 天** |
| **iLearning 期末繳交** | **2026-12-26（六）**（**不接受遲交**、占總成績 **15%**） | **尚未繳交**（目前 0 人；僅組長帳號可按「交作業」） |

### 三版本不同步現況（務必先決策對齊）
1. **遠端 GitHub `origin/main`（`114bb3f`）＆ Render Demo（`5f92cd7`）**：停在 12/05 較早版本，臺中 `prediction=DISABLED`、固定快照、無費率／步行路線／風險校準／新北 purge；GitHub `About` 仍寫「期中報告」、README 仍註記 YouTube 上傳中斷。
2. **本機已 Commit 未 Push（`340ae7d`，ahead 1）**：補上已驗證的 YouTube 不公開連結（`https://youtu.be/J015CCX04pM`），尚未 `git push`。
3. **本機未 Commit 12/05 功能大升級（最新）**：見 `final/IMPLEMENTATION_COMPLETION.md`，已通過 **65 Python 測試 + 3 前端測試 + Build**，包含：
   - 路外過期門檻調整（1500 分鐘）
   - 官方費率配對（732 場，626 場可解析汽車時租）＋預算篩選
   - 抵達時間（現在／+30／+60 分鐘）、車種（汽車／機車）、特殊車格（一般／身障／親子／電動車）
   - Valhalla 真實步行路線過濾與排序
   - 臺中獨立預測＋Isotonic 風險校準（`EXPERIMENTAL`，Top-1 有位率 +30m 從 84.34% → 96.28%）與抵達 Ground Truth 配對
   - Top-k 比較（1,140 查詢）與 Agent 消融實驗（20 故障情境）
   - 無候選人工介入續跑（Trace 記錄 `previous_query_id`）
   - 新北 4,966／5,047 筆越界標籤 purge 重訓
   - Render launcher 受限查詢時更新

---

## 一、12/16（三）現場報告前：最高優先待辦

### 1. 版本定案與遠端同步（GitHub + Render）
- [ ] 決定 12/16 現場展示與期末交付是否採用「**12/05 完整補齊版**」（建議採用，成果差異極大）。
- [ ] 確認新臺中模型權重（約 200 KB）與新設定檔（`config/taichung_fee_catalog.json` 等）之公開授權與 Git 白名單範圍。
- [ ] 將本機未 Commit 功能與 `340ae7d` 整理 commit，執行 `git push` 至 `origin/main`。
- [ ] 更新 GitHub Repository 的 `About` 說明（從「期中報告」改為期末專題簡介）與根目錄 `README.md`（移除舊版 YouTube 中斷敘述、同步最新實作與指標）。
- [ ] 重新部署 Render Demo（`https://parklens-final-demo.onrender.com/`），並執行公開 HTTP / UI / replay 實測確認可正常展示。

### 2. 衝高分加分實作（依 10/14、10/28 老師口頭偏好）
- [ ] **互動式「報告導覽模式 / Walk Me Through」**（10/14 老師私藏推薦，12/16 上台必備）：
  - 在前端新增導覽按鈕，依序高亮重點區塊（1. 條件與偏好輸入 → 2. 地圖與步行／費率篩選 → 3. 臺中風險校準與預測 → 4. Agent 多步驟決策 Trace → 5. 無候選人工介入續跑）並顯示解說卡片，避免報告失焦。
- [ ] **自然語言指令入口 ＋ 動態生成式 UI（Generative UI）**（10/14、10/28 老師點名高階加分）：
  - 新增自然語言查詢框（例：「30 分鐘後開車到台中市政府，預算 40 元內、步行 500 公尺內找車位」），展現下一個指令後自主多步驟調用工具（參數解析 → 資料檢查 → 費率／步行篩選 → 風險評估 → 輸出卡片與比較圖）直到任務完成才回報。
- [ ] **可插拔 Domain Know-How / 資料集切換展示**（10/14 泛化能力加分）：
  - 確保切換不同情境、規則／費率設定或快照時可即時套用，凸顯系統泛化能力而非寫死單一案例。

### 3. 12/16 現場簡報與口試對齊
- [ ] **精簡並更新期末 PPT 至 `≤ 20 頁`**（目前 24 頁；依 10/7 課堂更正與 iLearning `ppt 20 pages` 規格，不可超過 20 頁）。
  - 補入 12/05 新成果：費率／步行／車種篩選、臺中風險校準（PR-AUC、ECE、Top-1 提升）、20 故障情境消融實驗、新北 purge 重訓。
- [ ] **更新 3 分鐘現場 Demo 腳本與動線**（對齊 `final/ORAL_DEFENSE.md` 與最新版畫面／Walk Me Through）。
- [ ] **更新並演練口試問答（`final/ORAL_DEFENSE.md`）**：
  - 兩位組員皆須能完整解釋：系統架構、Agent 決策流程、各指標／圖表意義、Persistence vs RF/HGB 原因、實驗限制（絕對不可回答「這是 AI 寫的，我不知道」）。

---

## 二、12/26（六）iLearning 期末繳交前：完整交付物對齊

### 1. 六大基本繳交項目檢核（對照 iLearning `homework/77283`）
- [ ] **項目 1：`github with demo site`**
  - 確認 GitHub `main` 與線上 Render Demo 均為最終穩定版，且可由他人依 README 重現。
- [ ] **項目 2：`conference style draft`（`final/paper/ParkLens_Conference_Draft.pdf`）**
  - [ ] 同步更新為 12/05 最新系統架構、臺中校準與 Top-k 實驗、Agent 消融實驗、新北 purge 結果。
  - [ ] 檢查 9/30 寫作結構規範：Abstract（A-B-C-D-F 脈絡）、Introduction 倒數第二段條列 **3 個貢獻**＋末段交代文章結構、Related Work 直接相關 **>50%**＋優先近 5 年＋附 **Article Summary Table**（不含一般 Background）、系統架構圖 **≤5 個主要模組並編號**、Pseudocode 加行號並分區塊解說。
  - [ ] **【最嚴重紅線逐篇核對】** 人工逐一查核論文中**每一筆 Reference**（作者、年份、標題、會議／期刊、DOI/URL）皆真實存在，絕無 AI 虛構／空白文獻。
- [ ] **項目 3：`video 10 min`（目前 19:01，需重製／剪輯）**
  - [ ] 依 10/7 老師更正與 iLearning `video 10 min` 規格，製作 **≤ 10 分鐘** 的新版簡報＋真實操作 Demo 影片（涵蓋最新功能與 Walk Me Through／Generative UI 亮點）。
  - [ ] 上傳至 YouTube（確認「不公開」或「公開」權限可被老師與助教直接觀看）並掛上繁體中文字幕，更新 YouTube 連結至 GitHub `README.md` 與 `final/SUBMISSION_TEXT.txt`。
- [ ] **項目 4：`ppt 20 pages`**
  - [ ] 確認最終版 PPTX／PDF 為 **≤ 20 頁**且無跑版。
- [ ] **項目 5：`report : 專案解析 (DIC3) + Infograph (資訊圖表)`**
  - [ ] 同步更新 `final/report/ParkLens_DIC3_Report.pdf`（A-F、5 cores／3 trade-offs／10 details）至最新實作與實驗數據。
  - [ ] 同步更新 `final/infographic/ParkLens_Infographic.pdf` / `.png` 至最新數據與架構圖。
- [ ] **項目 6：`對話開發 log 匯出`**
  - [ ] 補齊 12/05 下午補齊功能及後續整合／加分功能開發之完整對話紀錄至 `final/logs/`。
  - [ ] 確認開發紀錄可於繳交附件或 GitHub 對應位置取得。

### 2. 加分與最終繳交收尾（「做越多分數越高」）
- [ ] 整理並確認所有加分附屬產出皆有條理、圖文並茂（額外完整報告、Infographic、AI 開發對話與排雷紀錄、完整驗證報告與測試證據）。
- [ ] 執行最終全套回歸測試（Python `unittest`、前端 `npm test` & `npm run build`、`verify_final_operations`）並更新 `final/VALIDATION.md` 與打包 ZIP。
- [ ] 更新 `final/SUBMISSION_TEXT.txt`（填妥最終 GitHub、Render Demo、YouTube 連結與 AI 使用揭露）。
- [ ] **由第 7 組組長（楊季溍）登入 iLearning 提交作業**（期限 **2026-12-26**，不接受遲交）。
- [ ] 提交後**重新開啟作業頁確認**：已顯示繳交成功、所有附件完整可下載、YouTube 連結可直接播放、GitHub 與 Demo 網址無誤，並截圖保存提交紀錄。

---

## 三、老師口頭紅線與高分檢核備忘（9/9–10/28 逐字稿彙整）

- **紅線 1（最高風險）**：嚴禁任何 AI 捏造／空白 Reference（中興大學曾有因此撤銷學位案例）。
- **紅線 2**：不可回答「AI 寫的，我不知道」；所有圖表、數字、演算法與設計取捨皆須能口頭解釋。
- **紅線 3**：不可偏離「AIoT／領域資料分析代理人」框架而只做靜態漂亮網頁；Agent 需能自主多步驟執行與調用工具直到完成任務。
- **加分原則（10/21）**：看努力程度與同儕互比，美感與產出豐富度（完整報告書、Infographic、AI 對話紀錄、問題排雷紀錄、Walk Me Through、Generative UI、泛化能力）越高分。
- **備註**：既有的 `文字稿/逐字稿彙整/物聯網_期中期末專案設定.md` 僅整理至 10/7，後續應以本待辦清單與最新課堂重點為準。
