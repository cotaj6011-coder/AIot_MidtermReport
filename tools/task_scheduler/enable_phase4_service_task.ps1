$ErrorActionPreference = "Stop"
$taskName = "SmartParking-Phase4-LocalService"
Enable-ScheduledTask -TaskName $taskName | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Host "Enabled and started: $taskName (http://127.0.0.1:8000)"
