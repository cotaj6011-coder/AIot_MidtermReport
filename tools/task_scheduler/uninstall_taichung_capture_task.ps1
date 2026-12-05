$ErrorActionPreference = "Stop"
$taskNames = "SmartParking-TaichungRoadside-Pilot", "SmartParking-TaichungOffstreet-Pilot", "SmartParking-TaichungBackup"
$taskNames | ForEach-Object {
    Disable-ScheduledTask -TaskName $_ -ErrorAction SilentlyContinue | Out-Null
    Unregister-ScheduledTask -TaskName $_ -Confirm:$false -ErrorAction SilentlyContinue
}
Write-Host "Removed: $taskNames. Captured data was not deleted."
