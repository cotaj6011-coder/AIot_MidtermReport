$taskNames = "SmartParking-TaichungRoadside-Pilot", "SmartParking-TaichungOffstreet-Pilot", "SmartParking-TaichungBackup"
$taskNames | ForEach-Object {
    $task = Get-ScheduledTask -TaskName $_ -ErrorAction SilentlyContinue
    if ($task) {
        $task | Select-Object TaskName,State
        Get-ScheduledTaskInfo -TaskName $_ | Select-Object LastRunTime,LastTaskResult,NextRunTime,NumberOfMissedRuns
    } else { Write-Host "NOT_INSTALLED: $_" }
}
