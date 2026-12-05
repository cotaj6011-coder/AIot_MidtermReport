#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "disable_taichung_capture_task.ps1")
& (Join-Path $PSScriptRoot "disable_phase4_service_task.ps1")
