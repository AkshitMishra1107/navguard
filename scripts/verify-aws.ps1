param([string]$AwsProfile = 'navguard', [string]$Region = 'ap-south-1', [string]$StackName = 'navguard')
# Native AWS CLI reads plus one non-capture Lambda invocation and SELECT 1.
# No Python runtime, SDK installation, profile changes or credential output.
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$privateDirectory = Join-Path $projectDirectory '.work\deployment'
[IO.Directory]::CreateDirectory($privateDirectory) | Out-Null
$verificationResults = [ordered]@{}
$verificationReport = [ordered]@{
    checked_at = [DateTime]::UtcNow.ToString('o'); region = $Region; checks = $verificationResults
    passed = $false; completed = $false
    scope = 'Disabled-capture infrastructure and connectivity only; no live ingestion, dbt execution or data parity is inferred.'
}
function Save-Verification {
    [IO.File]::WriteAllText((Join-Path $projectDirectory 'docs\aws-verification.json'), ($verificationReport | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
}
function Set-VerificationCheck([string]$Name, [bool]$Passed) {
    $verificationResults[$Name] = $Passed
    Save-Verification
}
function Invoke-NavguardAws([string[]]$CliArguments) {
    $response = & aws @CliArguments --profile $AwsProfile --region $Region --output json --no-cli-pager --cli-connect-timeout 10 --cli-read-timeout 20 2> (Join-Path $privateDirectory 'verification-error.log')
    if ($LASTEXITCODE -ne 0) { throw ('AWS ' + $CliArguments[0] + ' ' + $CliArguments[1] + ' failed; private diagnostic retained.') }
    return (($response -join [Environment]::NewLine) | ConvertFrom-Json)
}
Save-Verification
try {
    $stack = (Invoke-NavguardAws @('cloudformation','describe-stacks','--stack-name',$StackName)).Stacks[0]
    $verificationReport.stack_status = $stack.StackStatus
    Set-VerificationCheck 'stack_complete' ($stack.StackStatus -in @('CREATE_COMPLETE','UPDATE_COMPLETE'))
    $outputs = @{}
    foreach ($entry in $stack.Outputs) { $outputs[$entry.OutputKey] = $entry.OutputValue }
    [IO.File]::WriteAllText((Join-Path $privateDirectory 'stack-outputs.json'), ($outputs | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
    $captureParameters = @($stack.Parameters | Where-Object ParameterKey -in @('EnableCapture','DataUseAcknowledged'))
    Set-VerificationCheck 'live_capture_disabled' ($captureParameters.Count -eq 2 -and @($captureParameters | Where-Object ParameterValue -ne 'false').Count -eq 0)
    $resources = @((Invoke-NavguardAws @('cloudformation','list-stack-resources','--stack-name',$StackName)).StackResourceSummaries)
    $verificationReport.stack_resource_count = $resources.Count
    foreach ($label in @('RawBucket','CuratedBucket')) {
        $bucket = $outputs[$label]
        $block = (Invoke-NavguardAws @('s3api','get-public-access-block','--bucket',$bucket)).PublicAccessBlockConfiguration
        Set-VerificationCheck ($label+'_private') ($block.BlockPublicAcls -and $block.BlockPublicPolicy -and $block.IgnorePublicAcls -and $block.RestrictPublicBuckets)
        $encryption = (Invoke-NavguardAws @('s3api','get-bucket-encryption','--bucket',$bucket)).ServerSideEncryptionConfiguration.Rules
        Set-VerificationCheck ($label+'_encrypted') (@($encryption | Where-Object { $_.ApplyServerSideEncryptionByDefault.SSEAlgorithm -eq 'AES256' }).Count -gt 0)
        Set-VerificationCheck ($label+'_versioned') ((Invoke-NavguardAws @('s3api','get-bucket-versioning','--bucket',$bucket)).Status -eq 'Enabled')
        $policy = ((Invoke-NavguardAws @('s3api','get-bucket-policy','--bucket',$bucket)).Policy | ConvertFrom-Json)
        Set-VerificationCheck ($label+'_tls_only') (@($policy.Statement | Where-Object { $_.Effect -eq 'Deny' -and [string]$_.Condition.Bool.'aws:SecureTransport' -eq 'false' }).Count -gt 0)
    }
    $function = Invoke-NavguardAws @('lambda','get-function-configuration','--function-name',$outputs.CaptureFunction)
    Set-VerificationCheck 'lambda_active' ($function.State -eq 'Active' -and $function.Runtime -eq 'python3.12')
    Set-VerificationCheck 'lambda_capture_disabled' ($function.Environment.Variables.DATA_USE_ACKNOWLEDGED -eq 'false')
    $schedules = @($resources | Where-Object ResourceType -eq 'AWS::Scheduler::Schedule')
    $disabledCount = 0
    foreach ($schedule in $schedules) {
        $name = ($schedule.PhysicalResourceId -split '/')[-1]
        if ((Invoke-NavguardAws @('scheduler','get-schedule','--name',$name)).State -eq 'DISABLED') { $disabledCount++ }
    }
    Set-VerificationCheck 'three_schedules_disabled' ($schedules.Count -eq 3 -and $disabledCount -eq 3)
    $group = (Invoke-NavguardAws @('athena','get-work-group','--work-group',$outputs.AthenaWorkgroup)).WorkGroup.Configuration
    Set-VerificationCheck 'athena_scan_limit_enforced' ($group.EnforceWorkGroupConfiguration -and $group.BytesScannedCutoffPerQuery -eq 1000000000)
    Set-VerificationCheck 'athena_results_encrypted' ($group.ResultConfiguration.EncryptionConfiguration.EncryptionOption -eq 'SSE_S3')
    $tables = @((Invoke-NavguardAws @('glue','get-tables','--database-name','navguard_raw')).TableList)
    $expected = @($resources | Where-Object ResourceType -eq 'AWS::Glue::Table').Count
    $verificationReport.glue_table_count = $tables.Count
    Set-VerificationCheck 'glue_tables_registered' ($tables.Count -eq $expected -and $expected -gt 0)
    $accountId = (Invoke-NavguardAws @('sts','get-caller-identity')).Account
    $budget = (Invoke-NavguardAws @('budgets','describe-budget','--account-id',$accountId,'--budget-name',($StackName+'-monthly'))).Budget
    Set-VerificationCheck 'monthly_budget_5_usd' ([decimal]$budget.BudgetLimit.Amount -eq 5 -and $budget.BudgetLimit.Unit -eq 'USD')
    $eventPath = Join-Path $privateDirectory 'health-event.json'
    $responsePath = Join-Path $privateDirectory 'health-result.json'
    [IO.File]::WriteAllText($eventPath,'{"job":"healthcheck"}',[Text.UTF8Encoding]::new($false))
    $invocation = Invoke-NavguardAws @('lambda','invoke','--function-name',$outputs.CaptureFunction,'--payload',('fileb://'+$eventPath),$responsePath)
    $health = Get-Content -LiteralPath $responsePath -Raw | ConvertFrom-Json
    Set-VerificationCheck 'lambda_healthcheck' ($invocation.StatusCode -eq 200 -and -not $invocation.FunctionError -and $health.status -eq 'ready' -and $health.configuration_complete -and $health.capture_permitted -eq $false)
    $queryId = (Invoke-NavguardAws @('athena','start-query-execution','--work-group',$outputs.AthenaWorkgroup,'--query-string','SELECT 1 AS navguard_ready')).QueryExecutionId
    for ($attempt=0; $attempt -lt 12; $attempt++) {
        $execution = (Invoke-NavguardAws @('athena','get-query-execution','--query-execution-id',$queryId)).QueryExecution
        if ($execution.Status.State -in @('SUCCEEDED','FAILED','CANCELLED')) { break }
        Start-Sleep -Seconds 1
    }
    Set-VerificationCheck 'athena_connectivity_query' ($execution.Status.State -eq 'SUCCEEDED')
    $verificationReport.athena_probe_bytes_scanned = $execution.Statistics.DataScannedInBytes
    $verificationReport.completed = $true
    $verificationReport.passed = @($verificationResults.Values | Where-Object { -not $_ }).Count -eq 0
} catch {
    $verificationReport.error = $_.Exception.Message
} finally { Save-Verification }
$verificationReport | ConvertTo-Json -Depth 10
if (-not $verificationReport.passed) { exit 1 }
