param(
    [switch]$Offline,
    [switch]$Deploy,
    [switch]$Gemini,
    [switch]$InstallOnly,
    [string]$AwsProfile = ''
)
$ErrorActionPreference = 'Stop'
$env:SAM_CLI_TELEMETRY = '0'
$env:DO_NOT_TRACK = '1'
$env:POWERSHELL_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:VSCMD_SKIP_SENDTELEMETRY = '1'
if ($AwsProfile) { $env:AWS_PROFILE = $AwsProfile }
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
if ($InstallOnly -and ($Offline -or $Deploy -or $Gemini)) {
    throw 'Use -InstallOnly by itself; it installs tools without running release checks, APIs or deployment.'
}
if ($Offline -and $Deploy) { throw 'AWS deployment requires the installed DuckDB/dbt/SAM toolchain.' }
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
if (-not $Offline) {
    $pythonExecutable = Join-Path $projectDirectory '.venv-release\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonExecutable)) {
        python -m venv .venv-release
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the isolated release environment.' }
    }
    $temporaryDirectory = Join-Path $projectDirectory '.work\install-temp'
    New-Item -ItemType Directory -Force -Path $temporaryDirectory | Out-Null
    $previousTemp = $env:TEMP
    $previousTmp = $env:TMP
    try {
        $env:TEMP = $temporaryDirectory
        $env:TMP = $temporaryDirectory
        & $pythonExecutable -m pip install --retries 1 --timeout 15 -e '.[dev,dbt,aws,deploy,presentation]'
        if ($LASTEXITCODE -ne 0) {
            throw 'Dependency installation failed. No deployment was attempted. Run this command from a terminal with PyPI access.'
        }
    } finally {
        $env:TEMP = $previousTemp
        $env:TMP = $previousTmp
    }
    & $pythonExecutable -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Installed dependencies are inconsistent; see pip check output.' }
    $installationReceipt = @'
import importlib.metadata as metadata
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

packages = ["navguard", "duckdb", "PyYAML", "markdown-it-py", "dbt-core", "dbt-duckdb",
            "dbt-athena", "boto3", "pytest", "pytest-cov", "ruff", "pre-commit",
            "yamllint", "sqlfluff", "sqlfluff-templater-dbt", "aws-sam-cli", "cfn-lint",
            "reportlab", "Pillow"]
versions = {name: metadata.version(name) for name in packages}
receipt = {"recorded_at": datetime.now(timezone.utc).isoformat(),
           "python": sys.version.split()[0], "packages": versions,
           "pip_check_passed": True, "installation_complete": True,
           "external_services_verified": False, "end_to_end_complete": False}
Path("docs").mkdir(exist_ok=True)
Path("docs/toolchain-installation.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
print("Toolchain installed and checked. Receipt: docs/toolchain-installation.json")
'@
    $installationReceipt | & $pythonExecutable -
    if ($LASTEXITCODE -ne 0) { throw 'Toolchain installation receipt failed; required packages may be missing.' }
}
if ($InstallOnly) { return }
if (-not (Test-Path -LiteralPath $pythonExecutable)) { throw 'Python environment unavailable. Run without -Offline to install.' }
$env:PYTHONPATH = Join-Path $projectDirectory 'src'
$arguments = @('scripts/release_check.py')
if ($Offline) { $arguments += '--offline' }
if ($Deploy) { $arguments += '--deploy' }
if ($Gemini) { $arguments += '--gemini' }
& $pythonExecutable @arguments
if ($LASTEXITCODE -ne 0) { throw 'Release has unresolved gates; see docs/release-status.json for exact results.' }
