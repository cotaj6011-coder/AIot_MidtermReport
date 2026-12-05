$ErrorActionPreference = "Stop"
$taskNames = "SmartParking-TaichungRoadside-Pilot", "SmartParking-TaichungOffstreet-Pilot", "SmartParking-TaichungBackup"
$taskNames | ForEach-Object { Disable-ScheduledTask -TaskName $_ -ErrorAction SilentlyContinue | Out-Null }
Write-Host "Disabled: $taskNames"
