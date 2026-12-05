# Windows Task Scheduler 實際驗證報告

驗證時間：2026-11-11 23:51 至 2026-11-12 00:07（Asia/Taipei）

## 結論

**PARTIAL**。四個工作均 Enabled；Roadside、Offstreet、Backup 均有真實成功執行證據，LocalService 可由排程真正停止並以新 PID 恢復。正常觸發已驗證，但 StartWhenAvailable 的真正睡眠／Task Scheduler 服務中斷補跑尚未實證。未重新訓練模型、未開放外網、未 commit 或 push。

## 最終狀態

| 工作 | State | LastRunTime | LastTaskResult | NextRunTime |
|---|---|---|---:|---|
| SmartParking-TaichungRoadside-Pilot | Ready | 2026-11-12 00:06:06 | 0 | 2026-11-12 00:16:16 |
| SmartParking-TaichungOffstreet-Pilot | Ready | 2026-11-11 23:53:53 | 0 | 2026-11-12 03:15:15 |
| SmartParking-TaichungBackup | Ready | 2026-11-11 23:53:53 | 0 | 2026-11-12 03:45:45 |
| SmartParking-Phase4-LocalService | Running | 2026-11-11 23:56:56 | 0x41301（執行中） | Boot／Logon |

共同設定：`Enabled=true`、`StartWhenAvailable=true`、`MultipleInstances=IgnoreNew`。擷取與備份執行上限 4 分鐘、失敗後 5 分鐘重試一次；服務失敗後 1 分鐘重試，最多 3 次。

## 修復前後

| 項目 | 修復前 | 修復後 |
|---|---|---|
| Roadside 起始時間 | 啟用翌日 00:00 才開始重複 | 下一分鐘開始，每 10 分鐘重複 |
| 定時工作睡眠政策 | `WakeToRun=false` | Roadside／Offstreet／Backup 實際為 `WakeToRun=true` |
| LocalService 程序 | PowerShell `Start-Process` 子程序可在 Task 停止後殘留 | Task 直接執行 `tools/run_phase4_service.py`，停止會終止實際服務 PID |
| 電池政策 | 禁止電池啟動／轉電池即停止 | 維持；本機為無電池桌機，不全面解除安全限制 |
| 錯過排程 | `StartWhenAvailable=true` | 維持 |
| 防重複 | `IgnoreNew`＋capture lock | 維持 |

主機為 Gigabyte X570 AORUS ELITE 桌機，未偵測到 `Win32_Battery`；支援 S3、休眠、混合式睡眠與快速啟動。服務不需要週期喚醒，維持 `WakeToRun=false`，由 Boot／Logon triggers 恢復。

## 執行證據

- Offstreet：03:15 自動執行 LastResult 0；23:53 手動重驗 LastResult 0，observations 5 → 6，HTTP 200、1,413 筆。內容 SHA 未變但 observation 時間仍保留。
- Roadside：23:52 手動重驗成功；修復後 00:06 自動觸發，LastResult 0，observations 9 → 10，HTTP 200、10,195 筆。
- Roadside 持續性複驗：00:16:16 再次自動觸發成功，LastResult 0，observations 10 → 11，下一次為 00:26:26。
- Backup：23:53 手動重驗 LastResult 0；`capture_20261111T155318Z.sqlite3` 的 `PRAGMA integrity_check` 為 `ok`。
- LocalService：舊 PowerShell runner 停止後 PID 33760 仍殘留，確認為 Uvicorn 後移除。改為直接 Python action 後，停止 PID 48620 時 health 確實不可用且 PID 消失；重新啟動為 PID 52468，health `ok`。
- 網路：服務只監聽 `127.0.0.1:8000`；prediction 維持 `DISABLED`。
- 排程 XML：修復前與中間狀態已備份於 `data/scheduler_task_backups/`，共三個時間戳目錄，每組四個工作定義。

## 缺口與錯誤

- Roadside 在 2026-11-11 02:22:50 至 23:52:46 間無 observation，約 21 小時 30 分鐘，約相當於 128 個 10 分鐘時槽。原因是舊 trigger 的 start boundary 在隔日 00:00。此段保持缺失，未回填或偽造快照。
- Task Scheduler Operational event log 在主機上為 Disabled，因此無法取得既有 Event ID 歷程。根因改由 LastTaskResult、stderr、程序命令列與應用日誌確認。
- 兩種不影響其他系統工作的補跑模擬均未觸發：把一次性 trigger 設為過去時間，以及讓 Backup 在觸發點短暫 Disabled。Idle condition 阻擋後解除亦未補跑。三次皆由 finally 還原每日 03:45，且未產生假成功紀錄。這些情境不等同睡眠或 Task Scheduler 服務中斷，因此不能據此判定 Windows 的真正 missed-start recovery 失效。
- 舊 LocalService runner 曾因 Uvicorn stderr 被 PowerShell 視為錯誤而回傳 1；後續 `Start-Process` 版本又造成服務子程序殘留。直接 Python action 已通過實際停止／恢復測試。
- 直接 Python action 首次啟動曾因 `web` 不在 module path 回傳 1；加入專案根目錄後重驗成功。

## 尚存風險

- 未為驗證而實際讓電腦睡眠、重新開機或停止全域 Task Scheduler 服務；Wake、Boot、Logon 與補跑設定已讀回確認，但實體 S3／重開機與 StartWhenAvailable 行為仍需日後維護時段驗證。
- 工作使用 `Interactive` 使用者 principal；不依賴 VS Code 或 Codex，但登出後不保證服務持續存在。
- `source_updated_at` 仍不可驗證，資料只能稱為擷取時間觀測，不得宣稱來源即時性或抵達時可用量。
