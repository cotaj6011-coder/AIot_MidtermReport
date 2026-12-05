$ErrorActionPreference = "Stop"
$taskName = "SmartParking-Phase4-LocalService"
Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
Disable-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Out-Null
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "Removed: $taskName. Data and logs were preserved."
