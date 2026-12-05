#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskName = "SmartParking-Phase4-LocalService"
$python = (Get-Command python -ErrorAction Stop).Source
$runner = Join-Path $root "tools\run_phase4_service.py"
$action = New-ScheduledTaskAction -Execute $python `
    -Argument ('"' + $runner + '"') -WorkingDirectory $root
$triggers = @((New-ScheduledTaskTrigger -AtStartup), (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME))
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $triggers `
    -Settings $settings -Principal $principal `
    -Description "Localhost-only FastAPI service; independent from capture tasks; installed disabled." -Force | Out-Null
Disable-ScheduledTask -TaskName $taskName | Out-Null
Write-Host "Installed but DISABLED: $taskName"
