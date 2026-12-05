$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $root "web\frontend\dist\index.html"))) {
    throw "Frontend build missing. Run tools\build_phase4_frontend.ps1 first."
}
Set-Location $root
Write-Host "Phase 4 local demo: http://127.0.0.1:8000"
Write-Host "Foreground process only; press Ctrl+C to stop."
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
