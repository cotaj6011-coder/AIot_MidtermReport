#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "uninstall_phase4_service_task.ps1")
& (Join-Path $PSScriptRoot "uninstall_taichung_capture_task.ps1")
