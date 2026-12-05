# Phase 4.6 Windows 本地自動化擷取與穩定部署報告

## 部署決策

採用 Windows Task Scheduler + FastAPI localhost，不使用 IIS。

原因：目前是單機課程 Demo，FastAPI 已同時提供 API 與 Vite 靜態檔；IIS Reverse Proxy 需要額外安裝 IIS、URL Rewrite、ARR、服務帳號與憑證維護，沒有增加本機資料可靠性。Task Scheduler 已能提供開機／登入啟動、故障重啟、禁止重複執行與工作狀態。未來若需要 LAN、TLS、Windows Authentication 或多站台，再重新評估 IIS。

## 架構

```text
Task Scheduler
├─ Roadside capture (10 min) ─┐
├─ Offstreet capture (daily) ─┼─> SQLite WAL + raw payload + observations
├─ SQLite online backup ──────┘
└─ FastAPI localhost service ───> React/Leaflet + Agent API + operations monitor
```

FastAPI 與擷取工作互不依賴：網站停止不會中斷歷史累積；擷取失敗也不會停止網站或回傳假即時資料。

## 一鍵操作

所有工作安裝後預設 `Disabled`，再由明確的 enable 步驟啟用。此次已在正式主機完成安裝、修復與重新驗收；包含 AtStartup trigger 的建立仍需以「系統管理員身分」開啟 PowerShell。

```powershell
# 安裝但不啟用
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/install_all.ps1

# 正式啟用：開始擷取排程，並立即啟動 localhost FastAPI
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/enable_all.ps1

# 狀態與 health check
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/status_all.ps1

# 停止並停用
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/disable_all.ps1

# 移除工作；不刪資料、備份或日誌
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/uninstall_all.ps1
```

Local URL：<http://127.0.0.1:8000>。

## 排程設定

| 工作 | 頻率／觸發 | 重複控制 | 恢復／逾時 |
|---|---|---|---|
| Roadside capture | 10 分鐘 | Task `IgnoreNew` + `.capture.lock` | capture 無內部重試；Task 5 分鐘後重啟 1 次；4 分鐘上限 |
| Offstreet capture | 每日 03:15 | 同上 | capture 最多重試 2 次；Task 重啟 1 次；4 分鐘上限 |
| SQLite backup | 每日 03:45 | `IgnoreNew` | Online backup API、integrity check、保留 7 份 |
| FastAPI | 開機與使用者登入 | `IgnoreNew` | 1 分鐘後重啟，最多 3 次；無執行時間上限 |

路邊頻率依官方頁面每 10 分鐘；路外官方頁面公告每月，本專案只每日擷取一次。公告頻率不代表 `source_updated_at`。兩來源 payload 仍未提供可驗證來源更新時間，維持 `UNVERIFIED`。

## SQLite 與歷史可靠性

- `journal_mode=WAL`、`synchronous=NORMAL`、`busy_timeout=30s`。
- `observations(source, observed_at DESC)` 索引；每次成功擷取保留 observation，相同內容仍保留時間點。
- `payloads` 僅對 raw content 做 SHA-256 去重。
- `tools/backup_taichung_sqlite.py` 使用 SQLite online backup，完成後執行 `integrity_check`。
- Capture 主程序使用 atomic `.capture.lock`；10 分鐘後可回收 crash 遺留鎖。

## 監控

`GET /api/operations/status` 與前端監控列提供：

- 各來源最後成功擷取、capture age、觀測數、資料筆數。
- 連續失敗、最後錯誤、missing intervals、`ON_SCHEDULE/GAP_DETECTED`。
- SQLite integrity、WAL 儲存量、最新備份。
- 磁碟可用容量與比例、FastAPI service health。
- `source_updated_at` 與來源 freshness 保持獨立，未知時顯示 `UNVERIFIED`。

## 安全設定

- 服務腳本固定 `--host 127.0.0.1`；未開放外網。
- Trusted Host 與 CORS 預設僅 localhost。
- 管理更新端點拒絕非 loopback client。
- 可用 `TAICHUNG_ADMIN_TOKEN` 啟用 `X-Admin-Token`，真實 secret 不寫入 repository。
- Origin、Host 與未來 API base 皆由環境變數設定；範例檔不含秘密。
- Agent 預測仍為 `DISABLED`，沒有載入新北模型。

## 短時間 Pilot 證據

2026-11-11 02:07（Asia/Taipei）執行一次路邊擷取；距前次超過 10 分鐘，路外因未滿保守 60 分鐘限制而未請求。

- Roadside：HTTP 200、10,172 筆、quality valid、新 SHA、`source_updated_at=null/UNVERIFIED`。
- Observation：roadside 5 次、offstreet 4 次；沒有因內容去重遺失時間點。
- Backup：建立 `capture_20261110T180748Z.sqlite3`，integrity `ok`。
- Duplicate run：持有 `.capture.lock` 時 CLI 回傳 exit 2，寫入 `duplicate_run_suppressed`，未發來源請求。
- API interruption：自動化測試驗證 fetch failure、alert、retry/backoff、consecutive failure 與 Circuit Breaker。
- Service restart：第一次 health/database `ok`；停止後 endpoint 確認不可用；重啟後再次 `ok`。
- Operations：兩來源 `ON_SCHEDULE`、連續失敗 0、磁碟可用約 44.9%。

## 測試與驗收

- Python 全量 unittest：53 tests PASS。
- Frontend Vitest：2 tests PASS。
- Vite production build：74 modules PASS。
- npm production audit：0 vulnerabilities。
- PowerShell 16 個腳本 parser check：PASS。
- Browser console：0 errors／0 warnings。
- Browser screenshot：`docs/screenshots/phase4_6-operations.png`。
- Windows 工作狀態：四個工作均已安裝並 Enabled；最終狀態為三個 `Ready`、LocalService `Running`。

## 未來 Vercel 私有 Repository

前端已支援 `VITE_API_BASE_URL`，可由私有 Git Repository 建置至 Vercel；但 HTTPS Vercel 頁面不能安全依賴使用者電腦的 HTTP localhost API。正式雲端方案需二選一：

1. 前端仍本機同源部署（目前建議）。
2. 將 FastAPI／資料庫部署到受保護的 HTTPS 後端，設定精確 CORS、身分驗證與 secrets，再把 URL 注入 Vercel。

不得以公開 tunnel 暴露目前管理端點或 SQLite。

## 持續運作限制與 Phase 5

- Task Scheduler 使用互動式使用者 principal；Boot／Logon 可恢復服務，但登出後不保證持續執行。若要無人值守，需另行評估專用低權限服務帳號。
- 本機 Task Scheduler Operational event log 目前為 Disabled，因此本次無可用 Event ID 歷程；驗收改以 `LastRunTime`、`LastTaskResult`、專案日誌、PID 與 SQLite 寫入交叉驗證。
- Circuit Breaker 仍為單一 FastAPI process 記憶體狀態；多 process 部署需共享狀態。
- 建議先人工啟用 24 小時 Pilot，檢查 `status_all.ps1`、缺口與備份，再轉正式長期運作。
- Phase 5 優先加入通知通道、Ground Truth pairing、8 週資料覆蓋稽核；通過 Go/No-Go 前不得啟用臺中預測。

## 正式啟用狀態（2026-11-11 02:23 Asia/Taipei）

使用者已在系統管理員 PowerShell 完成 install 與 enable。FastAPI runner 的 stderr 處理問題已修正，並由既有 Task Scheduler action 重新啟動成功。

| 工作 | 實際狀態 | Enabled | LastResult | NextRun |
|---|---|---:|---:|---|
| SmartParking-TaichungRoadside-Pilot | Ready | true | 0 | 2026-11-12 00:00，之後每 10 分鐘 |
| SmartParking-TaichungOffstreet-Pilot | Ready | true | 尚未執行（0x41303） | 2026-11-11 03:15 |
| SmartParking-TaichungBackup | Ready | true | 0 | 2026-11-11 03:45 |
| SmartParking-Phase4-LocalService | Running | true | Running（0x41301） | Boot／Logon trigger |

實際證據：

- 手動觸發 Roadside task 成功，observation 由 5 增至 6；HTTP 200、10,160 筆、LastResult 0。
- 手動觸發 Backup task 成功，產生 `capture_20261110T182313Z.sqlite3`，integrity `ok`，包含 roadside 6／offstreet 4 observations。
- FastAPI health/database `ok`；網站 `http://127.0.0.1:8000` 回傳 HTTP 200。
- `netstat` 僅顯示 `127.0.0.1:8000`，未開放外網；prediction 維持 `DISABLED`。
- Operations monitor：service `HEALTHY`、兩來源 `ON_SCHEDULE`、連續失敗 0。
- 工作 principal 為使用者 `Justin`、LogonType `Interactive`，不依賴 VS Code 或 Codex，但需要使用者登入工作階段。
- FastAPI 已設定 Boot 與 Logon triggers；擷取／備份均有 `StartWhenAvailable` 與 `IgnoreNew`。

上述 02:23 狀態已由 2026-11-12 的重新驗收取代，最終證據與修復前後差異見 `SCHEDULER_VERIFICATION.md`。

## 重新驗收結論（2026-11-12）

- Offstreet 已於 03:15 自動成功，並於 23:53 手動重驗；observation 由 5 增至 6，LastResult 0。
- Roadside 原觸發器延至隔日才開始，造成 2026-11-11 02:22 至 23:52 約 21.5 小時缺口；未偽造或回填。觸發器已改為下一分鐘開始、每 10 分鐘重複，00:06 自動執行成功，observation 增至 10。
- 00:16 再次自動執行成功，LastResult 0，observation 由 10 增至 11，證明修復後重複觸發持續運作。
- Backup 23:53 手動重驗成功，最新備份 `integrity_check=ok`，包含 roadside 7／offstreet 6（備份建立當下） observations。
- LocalService 已改由 Task Scheduler 直接管理 Python 程序。停止測試確認舊 PID 消失且 health 不可用；重新啟動後以新 PID 恢復 `ok`，僅監聽 `127.0.0.1:8000`。
- 主機為無電池桌機，支援 S3／休眠。三個定時工作已實際套用 `WakeToRun=true`；服務維持 `WakeToRun=false` 並由 Boot／Logon 恢復。電池安全預設保留，不以全面解除限制取代風險評估。

最終狀態：**PARTIAL**。四工作與正常觸發均已實證，但 `StartWhenAvailable` 的真正睡眠／服務中斷補跑在不得睡眠、重開機或停止全域 Task Scheduler 的限制下仍未完成實證；設定值已讀回為 true，不以設定值冒充執行證據。
