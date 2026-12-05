#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "enable_taichung_capture_task.ps1")
& (Join-Path $PSScriptRoot "enable_phase4_service_task.ps1")
