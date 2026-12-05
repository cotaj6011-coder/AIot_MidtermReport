#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupDirectory = Join-Path $root "data\scheduler_task_backups\$stamp"
New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null

$captureTasks = @(
    "SmartParking-TaichungRoadside-Pilot",
    "SmartParking-TaichungOffstreet-Pilot",
    "SmartParking-TaichungBackup"
)
$serviceTask = "SmartParking-Phase4-LocalService"
$allTasks = $captureTasks + $serviceTask

foreach ($taskName in $allTasks) {
    Export-ScheduledTask -TaskName $taskName |
        Set-Content -LiteralPath (Join-Path $backupDirectory "$taskName.xml") -Encoding UTF8
}

$captureSettings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 4) `
    -RestartCount 1 -RestartInterval (New-TimeSpan -Minutes 5) `
    -MultipleInstances IgnoreNew -StartWhenAvailable -WakeToRun

foreach ($taskName in $captureTasks) {
    Set-ScheduledTask -TaskName $taskName -Settings $captureSettings | Out-Null
    Enable-ScheduledTask -TaskName $taskName | Out-Null
}

$roadsideTrigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1)) `
    -RepetitionInterval (New-TimeSpan -Minutes 10)
Set-ScheduledTask -TaskName "SmartParking-TaichungRoadside-Pilot" `
    -Trigger $roadsideTrigger | Out-Null

$serviceSettings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew -StartWhenAvailable
$python = (Get-ScheduledTask -TaskName $captureTasks[0]).Actions[0].Execute
$serviceRunner = Join-Path $root "tools\run_phase4_service.py"
$serviceAction = New-ScheduledTaskAction -Execute $python `
    -Argument ('"' + $serviceRunner + '"') -WorkingDirectory $root
Stop-ScheduledTask -TaskName $serviceTask -ErrorAction SilentlyContinue
Set-ScheduledTask -TaskName $serviceTask -Settings $serviceSettings `
    -Action $serviceAction | Out-Null
Enable-ScheduledTask -TaskName $serviceTask | Out-Null

$listeners = Get-NetTCPConnection -LocalAddress "127.0.0.1" -LocalPort 8000 `
    -State Listen -ErrorAction SilentlyContinue
foreach ($listener in $listeners) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    if ($process.CommandLine -match "web\.backend\.app:app|run_phase4_service\.py") {
        Stop-Process -Id $listener.OwningProcess -Force
    } else {
        throw "Port 8000 is owned by an unrelated process; service was not started."
    }
}
Start-ScheduledTask -TaskName $serviceTask

Write-Host "Backed up task XML to: $backupDirectory"
Write-Host "Applied desktop policy: capture/backup WakeToRun=true; service WakeToRun=false; battery safety defaults retained."
Write-Host "Roadside repetition starts within one minute and repeats every 10 minutes."
Write-Host "LocalService now runs as the Task Scheduler-owned Python process."
