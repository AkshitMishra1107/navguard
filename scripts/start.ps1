param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) { throw 'Create the virtual environment first; see README.md.' }
$env:PYTHONPATH = Join-Path $projectDirectory 'src'
if (-not (Test-Path -LiteralPath 'data/demo/navguard.sqlite') -and -not (Test-Path -LiteralPath 'data/demo/navguard.duckdb')) {
    & $pythonExecutable -m navguard demo
    if ($LASTEXITCODE -ne 0) { throw 'Demo build failed.' }
}
& $pythonExecutable -m navguard analytics
if ($LASTEXITCODE -ne 0) { throw 'Analytics refresh failed.' }
& $pythonExecutable -m navguard site
if ($LASTEXITCODE -ne 0) { throw 'Catalog build failed.' }
& $pythonExecutable -m navguard serve --port $Port
