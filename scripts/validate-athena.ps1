param(
    [string]$Python = 'python',
    [string]$AwsProfile = 'navguard',
    [string]$SdkProfile = $AwsProfile,
    [string]$Region = 'ap-south-1',
    [ValidatePattern('^navguard_validation_[a-z0-9]{6,16}$')]
    [string]$Namespace = ('navguard_validation_' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss')),
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
function Invoke-Python {
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "Python command failed with exit code $LASTEXITCODE" }
}
function Invoke-ValidationAws {
    & aws @args --profile $AwsProfile --region $Region --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS command failed with exit code $LASTEXITCODE" }
}

$root = Split-Path $PSScriptRoot -Parent
$directory = Join-Path $root ".work/athena-validation/$Namespace"
if (Test-Path -LiteralPath $directory) { throw 'Choose a new validation namespace for a fresh run' }
$null = New-Item -ItemType Directory -Path $directory
$template = Join-Path $directory 'template.json'
$fixture = Join-Path $directory 'fixture'
$inputFiles = Join-Path $directory 'input'
$database = Join-Path $fixture 'navguard.duckdb'
$stack = $Namespace.Replace('_', '-')
$environment = @{}

function Set-RunEnvironment([hashtable]$Values) {
    foreach ($name in $Values.Keys) {
        $environment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $Values[$name], 'Process')
    }
}

Push-Location $root
try {
    Set-RunEnvironment @{NAVGUARD_DB = $database; DBT_SEND_ANONYMOUS_USAGE_STATS = 'false'; DO_NOT_TRACK = '1'}
    if ($Apply) {
        Invoke-ValidationAws sts get-caller-identity --query Account --output text | Out-Null
    }
    Invoke-Python scripts/prepare_athena_validation.py --output $template
    Invoke-Python -m navguard --data-dir $fixture --backend duckdb demo
    Invoke-Python -m navguard --data-dir $fixture --backend duckdb cloud-export --output $inputFiles
    $dbtArgs = @('--project-dir', 'dbt', '--profiles-dir', 'dbt', '--log-path', (Join-Path $directory 'dbt-logs'))
    Invoke-Python -m dbt.cli.main build @dbtArgs --target local --target-path (Join-Path $directory 'dbt-local')
    if (-not $Apply) {
        Write-Output "Prepared the fictional fixture and DuckDB results in $directory"
        return
    }

    Invoke-ValidationAws cloudformation deploy --template-file $template --stack-name $stack `
        --parameter-overrides "Namespace=$Namespace" --no-fail-on-empty-changeset
    $outputRows = Invoke-ValidationAws cloudformation describe-stacks --stack-name $stack `
        --query 'Stacks[0].Outputs' --output json | ConvertFrom-Json
    $outputs = @{}
    foreach ($outputRow in $outputRows) { $outputs[$outputRow.OutputKey] = $outputRow.OutputValue }
    if ($outputs.AthenaWorkgroup -cne $Namespace -or $outputs.RawDatabase -cne "${Namespace}_raw" -or
        $outputs.AnalyticsDatabase -cne "${Namespace}_analytics" -or
        $outputs.SnapshotDatabase -cne "${Namespace}_snapshots" -or -not $outputs.CuratedBucket) {
        throw 'The stack outputs do not identify the requested validation resources'
    }

    $bucket = $outputs.CuratedBucket
    Set-RunEnvironment @{
        AWS_PROFILE = $SdkProfile
        AWS_DEFAULT_REGION = $Region
        NAVGUARD_ATHENA_WORKGROUP = $outputs.AthenaWorkgroup
        NAVGUARD_ATHENA_SCHEMA = $outputs.AnalyticsDatabase
        NAVGUARD_ATHENA_RAW_SCHEMA = $outputs.RawDatabase
        NAVGUARD_ATHENA_SNAPSHOT_SCHEMA = $outputs.SnapshotDatabase
        NAVGUARD_ATHENA_RESULTS = "s3://$bucket/athena-results/"
        NAVGUARD_DBT_DATA = "s3://$bucket/dbt/"
    }

    Invoke-ValidationAws s3 sync $inputFiles "s3://$bucket/input/" --only-show-errors
    Invoke-Python -m dbt.cli.main build @dbtArgs --target athena --target-path (Join-Path $directory 'dbt-athena')
    Invoke-Python scripts/check_parity.py --db $database --output (Join-Path $directory 'parity.json')
    Write-Output "Verified parity in $directory. Validation stack: $stack"
} finally {
    foreach ($name in $environment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
    }
    Pop-Location
}
