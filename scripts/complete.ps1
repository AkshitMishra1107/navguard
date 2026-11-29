param(
    [switch]$Offline,
    [switch]$Deploy,
    [switch]$Gemini,
    [switch]$InstallOnly,
    [switch]$VerifyOnly,
    [string]$AwsProfile = ''
)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
$env:SAM_CLI_TELEMETRY = '0'
$env:DO_NOT_TRACK = '1'
$env:DBT_SEND_ANONYMOUS_USAGE_STATS = 'false'
$env:__SAM_CLI_APP_DIR = Join-Path $projectDirectory '.work/sam-config'
if ($AwsProfile) { $env:AWS_PROFILE = $AwsProfile }
if ($InstallOnly -and ($Offline -or $Deploy -or $Gemini -or $VerifyOnly)) {
    throw 'Use -InstallOnly by itself.'
}
if ($Offline -and $Deploy) { throw 'Deployment requires the native toolchain.' }
$pythonExecutable = Join-Path $projectDirectory '.venv-release/Scripts/python.exe'
$deployPython = Join-Path $projectDirectory '.venv-deploy/Scripts/python.exe'
if (-not ($Offline -or $VerifyOnly)) {
    if (-not (Test-Path -LiteralPath $pythonExecutable)) {
        python -m venv .venv-release
        if ($LASTEXITCODE -ne 0) { throw 'Could not create project environment.' }
    }
    & $pythonExecutable -m pip install -c requirements/constraints.txt -e '.[dev,dbt,aws,deploy,presentation]'
    if ($LASTEXITCODE -ne 0) { throw 'Project installation failed.' }
    if (-not (Test-Path -LiteralPath $deployPython)) {
        & $pythonExecutable -m venv .venv-deploy
        if ($LASTEXITCODE -ne 0) { throw 'Could not create SAM environment.' }
    }
    & $deployPython -m pip install 'aws-sam-cli==1.174.1' 'cfn-lint==1.58.0'
    if ($LASTEXITCODE -ne 0) { throw 'SAM installation failed.' }
    & $pythonExecutable -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Project dependencies are inconsistent.' }
    & $deployPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'SAM dependencies are inconsistent.' }
}
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    throw 'Run scripts/complete.ps1 -InstallOnly first.'
}
if ($InstallOnly) { return }
$env:PYTHONPATH = Join-Path $projectDirectory 'src'
$arguments = @('scripts/release_check.py')
if ($Offline) { $arguments += '--offline' }
if ($Deploy) { $arguments += '--deploy' }
if ($Gemini) { $arguments += '--gemini' }
& $pythonExecutable @arguments
if ($LASTEXITCODE -ne 0) { throw 'Checks failed; see docs/release-status.json.' }
