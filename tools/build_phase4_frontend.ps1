$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$portableNode = Join-Path $root ".tools\node-v24.22.2-win-x64"
if (Test-Path $portableNode) { $env:Path = "$portableNode;$env:Path" }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw "Node/npm not found. Install Node.js 24 LTS or restore the verified portable Node under .tools."
}
Push-Location (Join-Path $root "web\frontend")
try {
    npm.cmd install
    npm.cmd run build
    npm.cmd test
} finally { Pop-Location }
