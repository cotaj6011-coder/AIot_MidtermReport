$ErrorActionPreference = "Stop"
$taskName = "SmartParking-Phase4-LocalService"
Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
Disable-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Out-Null
Write-Host "Stopped and disabled: $taskName"
