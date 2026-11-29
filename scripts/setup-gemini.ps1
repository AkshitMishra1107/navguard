param([string]$Model = '')
# Credential entry only: no graphical framework, network call or provider test.
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
$env:PYTHONPATH = Join-Path $projectDirectory 'src'
$scriptArguments = @((Join-Path $PSScriptRoot 'store_gemini_key.py'))
if ($Model) { $scriptArguments += @('--model', $Model) }
& $pythonExecutable @scriptArguments
if ($LASTEXITCODE -ne 0) { throw 'Private key setup failed; no credential was printed.' }
