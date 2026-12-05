#Requires -RunAsAdministrator
param([int]$IntervalMinutes = 10)
$ErrorActionPreference = "Stop"
if ($IntervalMinutes -lt 5) { throw "IntervalMinutes must be at least 5." }
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = (Get-Command python -ErrorAction Stop).Source
$roadsideTask = "SmartParking-TaichungRoadside-Pilot"
$offstreetTask = "SmartParking-TaichungOffstreet-Pilot"
$backupTask = "SmartParking-TaichungBackup"
$script = Join-Path $root 'tools\capture_taichung.py'
$roadsideAction = New-ScheduledTaskAction -Execute $python -Argument ('"' + $script + '" --source roadside --timeout 30 --max-retries 0') -WorkingDirectory $root
$offstreetAction = New-ScheduledTaskAction -Execute $python -Argument ('"' + $script + '" --source offstreet --timeout 30 --max-retries 2') -WorkingDirectory $root
$backupAction = New-ScheduledTaskAction -Execute $python -Argument ('"' + (Join-Path $root 'tools\backup_taichung_sqlite.py') + '" --retain 7') -WorkingDirectory $root
$roadsideTrigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1)) `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$offstreetTrigger = New-ScheduledTaskTrigger -Daily -At "03:15"
$backupTrigger = New-ScheduledTaskTrigger -Daily -At "03:45"
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 4) `
    -RestartCount 1 -RestartInterval (New-TimeSpan -Minutes 5) `
    -MultipleInstances IgnoreNew -StartWhenAvailable -WakeToRun
Register-ScheduledTask -TaskName $roadsideTask -Action $roadsideAction -Trigger $roadsideTrigger `
    -Settings $settings -Description "Taichung roadside 10-minute capture pilot; installed disabled." -Force | Out-Null
Register-ScheduledTask -TaskName $offstreetTask -Action $offstreetAction -Trigger $offstreetTrigger `
    -Settings $settings -Description "Taichung offstreet daily capture pilot; installed disabled." -Force | Out-Null
Register-ScheduledTask -TaskName $backupTask -Action $backupAction -Trigger $backupTrigger `
    -Settings $settings -Description "Taichung SQLite online backup; installed disabled." -Force | Out-Null
Disable-ScheduledTask -TaskName $roadsideTask | Out-Null
Disable-ScheduledTask -TaskName $offstreetTask | Out-Null
Disable-ScheduledTask -TaskName $backupTask | Out-Null
Write-Host "Installed but DISABLED: $roadsideTask, $offstreetTask, $backupTask"
Write-Host "Review API policy, then explicitly run enable_taichung_capture_task.ps1."
