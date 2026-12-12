# 2026-12-05 功能補齊與驗證

本文件描述本次新增的程式功能；先前已發布的影片、論文、簡報及 Render 版本是上一版，不能用來宣稱本次新增功能已公開部署。

## 已實作

| 原缺口 | 完成內容 | 證據 |
|---|---|---|
| 路外過期門檻 | 路邊 30 分鐘、路外每日擷取容許 1 小時延遲（1500 分鐘）；Agent、更新器及 API 使用同一設定。路外仍是歷史燈號，不是即時空位數 | `config/taichung_refresh_policy.json` |
| 預算篩選 | 官方費率唯一名稱精確配對 732 場，626 場可解析汽車時租；超預算排除，未知費率可明確排除；解析採公告最高時租估算並保留全文與來源 | `config/taichung_fee_catalog.json` |
| 抵達／車種／特殊車格 | API 與畫面提供現在、30／60 分鐘；汽車／機車；一般／身障／親子／電動車。一般路邊不混入身障、親子、卸貨格；路外機車使用 TotalMotor 與對應燈號 | `src/agent/taichung_mvp.py`、`web/frontend/src/App.tsx` |
| 步行限制 | 可選 Valhalla pedestrian 路網；用實際路線長度過濾並排序。最多檢查最近 20 個符合其他條件的資源；查不到路線即排除，不將直線當路線 | `src/services/pedestrian_routes.py` |
| 臺中預測 | 臺中一般路段獨立訓練，+30／+60 分鐘數值與滿位風險推論接上 API／排序／UI；無 pickle 的 JSON 推論 | `tools/train_taichung.py`、`src/services/taichung_prediction.py` |
| 風險校準 | 60% 訓練、10% isotonic 校準、10% 選模型及風險門檻、20% 測試；各分界清除跨界目標 | `final/evidence/taichung_training_report.json` |
| 抵達 Ground Truth | 配對抵達後 0–10 分鐘第一筆有效觀測，未到時間 pending、資料缺失 missing；不補零；保留 observation SHA | `tools/evaluate_taichung.py` |
| Top-k 與消融 | 1140 個歷史查詢，比較固定最近、觀測排序、加入風險；20 個控制故障情境比較 retry、fail-fast、品質閘門 | `final/evidence/taichung_topk_comparison.json`、`taichung_agent_ablations.json` |
| 人工介入續跑 | 無候選時顯示調整入口；放寬只改表單，需再次確認送出；新查詢 Trace 記錄 previous_query_id | API／UI／前端測試 |
| 新北標籤越界 | 清除訓練 4966、驗證 5047 筆越界標籤，重新訓練四個 RF／HGB；驗證集選模，完整測試集分批評估 | `tools/retrain_new_taipei.py`、`final/evidence/new_taipei_purged_training.json` |
| 公開執行模式 | Render launcher 開啟受限的查詢時更新；保留離線模式；公開頁狀態與 localhost 管理限制分開 | `final/deployment/start_render.py`、`web/backend/app.py` |

## 臺中實測

訓練資料截止 2026-12-05 17:06:20（臺北），一般車格、無故障感測器路段觀測 1,227,836 筆、361 個路段。未滿八週，來源更新時間也仍未驗證，因此標示 `EXPERIMENTAL`，不宣稱通過 production Go。

| 指標 | +30 分鐘 | +60 分鐘 |
|---|---:|---:|
| 測試列 | 207,473 | 213,556 |
| 選用數值模型 | Persistence | Persistence |
| MAE（格） | 1.168634 | 1.585874 |
| 滿位 PR-AUC | 0.798981 | 0.749751 |
| Brier Score | 0.082239 | 0.093226 |
| ECE | 0.004524 | 0.005612 |
| 校準風險門檻 | 0.365979 | 0.349855 |
| 測試滿位 recall | 0.790498 | 0.795206 |

驗證集風險門檻以 recall ≥ 0.8 選擇，測試集略低於 0.8；不能宣稱通過該生產標準。數值模型選擇由驗證集決定，樹模型沒有超越 Persistence，沒有強行用複雜模型取代它。滿位定義為一般車格可用數等於零。

即時推論使用十分鐘內最新觀測作為目前佔用代理，回傳觀測時間、觀測年齡與目標抵達時間；有故障、太舊、未訓練車格種類或模型評估截止之前的重播，均不輸出偽預測。線上有資料延遲，與零延遲歷史評估的條件不同。

| Top-1 有位觀測率（可判定案例） | +30 分鐘 | +60 分鐘 |
|---|---:|---:|
| 固定最近距離 | 84.34% | 85.77% |
| 觀測排序、無預測 | 93.54% | 91.87% |
| 加入校準風險排序 | 96.28% | 95.73% |

每個 horizon 570 個查詢；可判定分別 511／492 個，另有 59／78 個未知。完整報告含所有查詢分母的成功率下界、Top-3／Top-5 與標籤涵蓋率。**這是抵達後有位的觀測代理，不是真正駕駛成功停入的實地成功率**。五個固定目的地、每六筆測試快照一個查詢，不能代表全城市所有使用者。

## 新北重訓

本機可用 RAM 約 2 GB，因此每個 horizon 以固定 seed reservoir 抽取最多 500,000 訓練與 100,000 驗證列，四個模型皆重訓；**不是全量 fitting**。全部 9,178,935 筆測試列仍逐批評估，原模型與原報告保留，新結果寫入 `models/new_taipei/purged/` 與獨立 report。驗證集仍選 Persistence。原完整 fitting 入口也已補上標籤邊界排除。

## 驗證與狀態

- Python 65 項、前端 3 項測試與正式 build 通過。
- HTTP smoke：30／60 分鐘預測、40 元預算、機車、親子及真實 pedestrian 路線均成功。
- 瀏覽器已操作抵達預測、顯示滿位機率及無候選人工調整；未出現自動放寬後直接送出。
- 4 concurrent、40 次真實 loopback HTTP 快照查詢全數 200；P95 0.255 秒。此數字不含外部擷取、路由及 Render 冷啟動。
- 獨立服務程序實際終止並重啟成功，SQLite 觀測筆數保留；既有 8000 排程服務也已重新啟動，health 顯示臺中研究模型。
- 四個排程有 StartWhenAvailable；擷取與備份 WakeToRun。它們仍是 Interactive principal，重開機後需登入；沒有改成背景 SYSTEM 帳號。
- 本次未讓使用者電腦進入睡眠或重開機，不能把設定檢查當成硬體恢復驗證。
- 乾淨解壓的本機部署包，使用 Render launcher 成功執行受限即時擷取，觀測筆數 1→2，回傳 8 筆研究預測；首次更新查詢約 3.67 秒。此環境沒有 Docker，尚未驗證真正 Render 冷啟動。
- 本次尚未 commit／push 或更新公開 Render；新模型約 200 KB，屬先前明確排除公開的模型權重，須另外確認公開授權。
- 既有影片、論文、簡報仍描述前一版；本文件為功能版本差異紀錄，不能宣稱那些成品已同步更新。

## 重現方式

於專案根目錄執行：

```powershell
python -m tools.update_taichung_fees
python -m tools.train_taichung
python -m tools.evaluate_taichung
python -m tools.retrain_new_taipei
python -m unittest discover -s tests -q
python -m tools.verify_final_operations
```

已發出的線上預測到達目標時間後，執行 `python -m tools.evaluate_taichung --logged-only`，重新讀取本機擷取觀測並配對結果；這個指令不重訓模型。模型或費率檔更新後，需重啟服務載入。

前端在 `web/frontend` 執行 `npm test`、`npm run build`。本機入口為 http://127.0.0.1:8000 。

資料欄位依據：[官方路邊車格定義](https://data.gov.tw/dataset/158166)、[官方停車場費率](https://data.gov.tw/dataset/116052)。路線依據：[Valhalla pedestrian API](https://valhalla.github.io/valhalla/api/route/api-reference/)。
