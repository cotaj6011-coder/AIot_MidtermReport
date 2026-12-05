$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$logDirectory = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$stdoutLog = Join-Path $logDirectory "phase4_service.stdout.log"
$stderrLog = Join-Path $logDirectory "phase4_service.stderr.log"
$python = (Get-Command python -ErrorAction Stop).Source
$env:PYTHONUNBUFFERED = "1"
$process = Start-Process -FilePath $python `
    -ArgumentList @("-m", "uvicorn", "web.backend.app:app", "--host", "127.0.0.1", "--port", "8000", "--no-access-log") `
    -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog -Wait -PassThru
exit $process.ExitCode
