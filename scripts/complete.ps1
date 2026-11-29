param(
    [switch]$Offline,
    [switch]$Deploy,
    [switch]$Gemini,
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
        & $pythonExecutable -m pip install --retries 1 --timeout 15 -e '.[dev,dbt,aws,deploy]'
        if ($LASTEXITCODE -ne 0) {
            throw 'Dependency installation failed. No deployment was attempted. Run this command from a terminal with PyPI access.'
        }
    } finally {
        $env:TEMP = $previousTemp
        $env:TMP = $previousTmp
    }
}
if (-not (Test-Path -LiteralPath $pythonExecutable)) { throw 'Python environment unavailable. Run without -Offline to install.' }
$env:PYTHONPATH = Join-Path $projectDirectory 'src'
$arguments = @('scripts/release_check.py')
if ($Offline) { $arguments += '--offline' }
if ($Deploy) { $arguments += '--deploy' }
if ($Gemini) { $arguments += '--gemini' }
& $pythonExecutable @arguments
if ($LASTEXITCODE -ne 0) { throw 'Release has unresolved gates; see docs/release-status.json for exact results.' }
