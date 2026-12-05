#Requires -RunAsAdministrator
$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "install_taichung_capture_task.ps1")
& (Join-Path $PSScriptRoot "install_phase4_service_task.ps1")
Write-Host "All tasks installed DISABLED. Review status before enable_all.ps1."
