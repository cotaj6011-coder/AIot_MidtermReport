# Phase 4.5 臺中即時更新、快照修復與歷史累積報告

## 結論

Phase 4.5 已完成受限即時更新：有效快照直接使用；過期快照才在 TTL、Single-flight、來源別最短間隔、每小時限流、Retry/Backoff、Timeout 與 Circuit Breaker 保護下重新擷取。只有 HTTP、JSON 與品質閘門都成功，Agent 才讀取新 observation；失敗時仍由 stale gate 拒絕，不回傳假即時結果。

臺中預測維持 `DISABLED`，未載入新北模型。

## 時間語意

| 欄位 | 定義 |
|---|---|
| `captured_at` / `observed_at` | 本系統成功觀測官方端點的時間 |
| `source_updated_at` | 來源內容明確提供的更新時間；目前兩來源皆無法取得 |
| content change time | 只能由 SHA-256 與相鄰 observation 判定「兩次觀測間曾改變」，不能推定精確變更時刻 |

重新下載到相同 SHA-256 仍新增 observation，但共用去重後的 raw payload。`source_updated_at=null` 時一律顯示 `UNVERIFIED`。

## 安全更新控制

設定：`config/taichung_refresh_policy.json`。

- Freshness gate：30 分鐘。
- TTL status cache：10 秒。
- Single-flight：同來源併發更新合併為一個 owner，其餘等待結果。
- 來源最短間隔：路邊 600 秒、路外 3600 秒。
- 每來源每小時 HTTP attempt 上限：12 次；以最壞 retry 次數保守估算。
- Timeout：30 秒；Retry：2 次，沿用 capture exponential backoff。
- Circuit Breaker：連續 3 次失敗後開啟 300 秒。
- 手動更新也受相同 Rate Limit 與 Circuit Breaker 約束。

## 官方頁面核對

2026-11-11 檢查 data.gov.tw：路邊資料集公告更新頻率為每 10 分鐘；路外資料集公告為每月；兩者均為政府資料開放授權條款第 1 版且免費。頁面沒有找到明確請求 quota，因此採本專案更保守的本機限制。公告頻率不是 `source_updated_at`，不得用來宣稱內容新鮮度。結構化證據：`data/taichung_capture/dataset_policy_evidence.json`。

## 真實 API 短 Pilot

命令：

```powershell
python tools/capture_taichung.py --source all --timeout 30 --max-retries 2
python tools/monitor_taichung.py
```

執行時間：2026-11-11 01:50（Asia/Taipei），每來源一次工作，未建立循環。

| 來源 | HTTP | 品質 | 筆數 | SHA 結果 | source time |
|---|---:|---|---:|---|---|
| roadside | 200 | valid | 10,185 | 新內容 | UNVERIFIED |
| offstreet | 200 | valid | 1,413 | 與既有內容相同，但新增 observation | UNVERIFIED |

Pilot 後 observation：roadside 4 次／3 個 SHA；offstreet 4 次／1 個 SHA。即時 Agent 查詢回傳 `status=ok`、5 個候選，兩來源 action 都是 `use_valid_snapshot`，未觸發額外網路請求。

## 歷史累積

SQLite 新增 `observations` 表，每次成功擷取保存 source、observed_at、SHA-256、source_updated_at、raw_path、quality 與 duplicate flag。既有 `capture_events` 可自動遷移。Connector 改讀最新 observation，因此內容未改變也不會形成觀測時間缺口。

保留政策：observations、capture_events 與被引用 raw payload 保留；capture log 90 天、alert log 180 天。`python tools/maintain_taichung_capture.py` 預設 dry-run，只有 `--apply` 才修改日誌。

## Windows Task Scheduler

下列命令只建立工作，安裝後保持 Disabled：

```powershell
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/install_taichung_capture_task.ps1
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/status_taichung_capture_task.ps1
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/enable_taichung_capture_task.ps1
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/disable_taichung_capture_task.ps1
powershell -ExecutionPolicy Bypass -File tools/task_scheduler/uninstall_taichung_capture_task.ps1
```

路邊工作每 10 分鐘，capture 本身不重試，Task 失敗最多重啟 1 次，最壞每小時 12 attempts；路外每日 03:15。`IgnoreNew` 防止重疊，重啟間隔 5 分鐘，單次上限 4 分鐘。此次未執行 install 或 enable。

## 測試

最終結果：Python 49 tests PASS；Frontend Vitest 2 tests PASS；Vite production build 74 modules PASS；npm production audit 0 vulnerabilities；browser console 0 error／0 warning。

- 重複內容仍產生 observation，Connector 讀最新 observed_at。
- 過期快照僅在 valid capture 後更新。
- 兩個併發請求只有一次 capture（OWNER／JOINED）。
- 最短間隔、每小時限流與 Circuit Breaker 阻止額外請求。
- API current mode 執行 refresh check；replay mode 不觸發更新。
- 真實 Pilot 驗證新內容與 unchanged observation 兩條路徑。
- 前端 production build、Vitest 與瀏覽器 QA。

瀏覽器證據：`docs/screenshots/phase4_5-current-data.png`；Current mode、4 次 observation、UNVERIFIED source time 與手動更新限流提示皆可見，console 0 error／0 warning。

## 剩餘風險與 Phase 5

- 官方 payload 仍無來源更新 timestamp，故「最新擷取」不等於「來源最新內容」。
- Circuit Breaker 是單一 FastAPI process 記憶體狀態；若未來多 process 部署，需移至共享儲存。
- Task Scheduler 尚未啟用；先觀察 24 小時 Pilot，再決定長期排程。
- Phase 5 應加入 Ground Truth pairing、資料延遲分布與缺口告警；滿 8 週且通過 Go/No-Go 後才評估臺中預測。
