$taskName = "SmartParking-Phase4-LocalService"
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task) {
    $task | Select-Object TaskName,State
    Get-ScheduledTaskInfo -TaskName $taskName | Select-Object LastRunTime,LastTaskResult,NextRunTime,NumberOfMissedRuns
} else { Write-Host "NOT_INSTALLED: $taskName" }
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 3
} catch {
    Write-Warning "FastAPI health endpoint unavailable: $($_.Exception.Message)"
}
