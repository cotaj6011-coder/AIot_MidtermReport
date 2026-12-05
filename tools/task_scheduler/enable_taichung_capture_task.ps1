$ErrorActionPreference = "Stop"
$taskNames = "SmartParking-TaichungRoadside-Pilot", "SmartParking-TaichungOffstreet-Pilot", "SmartParking-TaichungBackup"
$taskNames | ForEach-Object { Enable-ScheduledTask -TaskName $_ | Out-Null }
Write-Host "Enabled: $taskNames. This does not force an immediate run."
