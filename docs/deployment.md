# AWS deployment

The region is **ap-south-1**. Browser login through the `navguard` AWS CLI
profile passed STS authentication. The private `navguard` stack was deployed
successfully on 29 November 2026: CloudFormation returned `CREATE_COMPLETE`
after a reviewed change set containing 36 additions. Live capture and all three
schedules are configured disabled. The budget notification threshold is USD 5
per month; it is not a spending cap. No email subscriber was supplied.

All 19 post-deployment checks passed on 30 November 2026. They covered the
private, encrypted, versioned S3 buckets and their TLS policies, disabled
schedules, Lambda health, the Athena workgroup and connectivity, 15 Glue
tables, and the USD 5 budget notification. The run is recorded in
[`aws-verification.json`](aws-verification.json).

Use `aws login --profile navguard --region ap-south-1` to refresh the profile
before repeating the checks. The account and credit expiry dates remain unknown.

## Deployment without installing SAM CLI

The capture Lambda uses the standard library and AWS runtime-provided boto3.
`scripts/prepare_aws_template.py` creates a small SAM `InlineCode` template from
the exact canonical Lambda source. It preserves CloudFormation intrinsics,
sets the required inline handler to `index.handler`, records source/template
checksums privately and refuses templates larger than the direct API limit.
The AWS CLI and CloudFormation's server-side SAM transform perform deployment;
this does not establish DuckDB/dbt or Athena data parity.

```powershell
$env:AWS_PROFILE = 'navguard'
.\.venv\Scripts\python.exe scripts/prepare_aws_template.py
aws cloudformation validate-template --template-body file://.work/deployment/template.json --region ap-south-1
aws cloudformation deploy --template-file .work/deployment/template.json --stack-name navguard --region ap-south-1 --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --no-fail-on-empty-changeset --parameter-overrides EnableCapture=false DataUseAcknowledged=false ReserveCaptureConcurrency=false MonthlyBudgetUSD=5
.\scripts\verify-aws.ps1 -AwsProfile navguard -Region ap-south-1
```

The account's observed Lambda concurrency quota is 10. Reserving one execution
would violate Lambda's required unreserved capacity, so this deployment omits
the optional reservation. Accounts with sufficient quota may opt into a
single reserved execution using `ReserveCaptureConcurrency=true`.

The native verifier uses only the installed AWS CLI. Its write operations are
one non-capture Lambda health invocation and an Athena `SELECT 1`; all other
operations read configuration. The health check performs no source download,
S3 write or notification. A successful probe is not a live-data acceptance test.

References: [SAM InlineCode](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-function.html),
[AWS CLI deployment](https://docs.aws.amazon.com/cli/latest/reference/cloudformation/deploy.html).

## Deploy a disabled capture stack

Use an AWS role with appropriate provisioning permissions, not the root user.
MFA and account billing controls remain account-side acceptance checks.
Install AWS SAM CLI and the project AWS extras in your own environment.

```powershell
python -m pip install -e ".[dev,dbt,aws]"
python scripts/generate_infra.py
sam validate --template-file infra/template.yaml --lint
sam build --template-file infra/template.yaml
sam deploy --guided --stack-name navguard --region ap-south-1
```

Keep `EnableCapture=false` and `DataUseAcknowledged=false` until source
permissions and Phase 0 arrangements are resolved. The template creates
versioned, private, encrypted S3 buckets; TLS-only bucket policies; SNS;
CloudWatch alarms and short log retention; an SSM source URL; disabled
capture/heartbeat schedules; an Athena workgroup with a 1 GB per-query scan
limit; a budget alert; and projected Glue Parquet tables.

An optional AlertEmail subscription requires the recipient's normal SNS
confirmation. Budget alerts are notifications, not hard spending caps.
The fixed catalog names `navguard_raw`, `navguard_analytics`, `navguard_snapshots`
and the workgroup `navguard` are intended for one stack in the account/region.

## GitHub OIDC

Provision or select the standard GitHub OIDC provider with audience
`sts.amazonaws.com`. Deploy `infra/github-oidc.yaml` with your exact
`owner/navguard` and provider ARN. Its trust condition allows only the
repository's `main` branch; pull-request code cannot assume the role.

Replace all `REPLACE_*` values in `infra/runtime-policy.json` from the stack
outputs and your account ID, review it, then attach it to the runtime role.
The deployment role is separate and needs CloudFormation/SAM provisioning
permissions and a scoped CloudFormation service role where appropriate.
Do not attach the runtime policy to a public assistant or store access keys
in GitHub secrets.

Set repository variables:

| Variable | Value |
|---|---|
| NAVGUARD_RAW_BUCKET | Stack RawBucket output |
| NAVGUARD_CURATED_BUCKET | Stack CuratedBucket output |
| NAVGUARD_ALERT_TOPIC | Stack AlertTopic output |
| NAVGUARD_RUNTIME_ROLE | Main-branch runtime role ARN |
| NAVGUARD_DEPLOY_ROLE | Reviewed deployment role ARN |
| NAVGUARD_LIVE_ENABLED | true only when live operation is authorized |
| NAVGUARD_ISSUES_ENABLED | true to synchronize controls to GitHub Issues |
| NAVGUARD_DEPLOY_ENABLED | true to enable the gated deployment workflow |

The main schedule is provisionally 23:30 IST, with a second capture at 02:30
IST. Nightly workflows follow at 00:05 and 02:35 IST. Replace these with
measured source update times. GitHub scheduled jobs may be delayed; the
independent AWS heartbeat is the missing-run control.

## Cloud acceptance

Use the validation stack to check the adapter against fictional data. It provisions a
private bucket with seven-day object expiry, an encrypted Athena workgroup with a
100 MB per-query cutoff, and three Glue databases in a unique namespace. The source
table definitions come from the same template as the deployment. The validation
template contains no capture jobs.

```powershell
# From a PowerShell session using the project environment with dbt and AWS extras.
./scripts/validate-athena.ps1
./scripts/validate-athena.ps1 -Apply -AwsProfile navguard -Region ap-south-1
```

The first command builds and exports the fixture and runs DuckDB without contacting
AWS. The second command creates a new validation namespace, runs both adapters, and
writes `parity.json` alongside the dbt results under `.work/athena-validation/`.
If the SDK's login refresh fails, configure an AWS profile using the CLI as its
`credential_process` and pass it as `-SdkProfile`. The `-AwsProfile` argument
continues to identify the profile used for the AWS CLI commands. [AWS CLI credential process](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html)

The recorded run built 15 models and one snapshot with 35 passing tests per
adapter. All model counts and the exact summed NAV matched on the same fixture.
Keep private run results and publish aggregate evidence. CloudFormation
identifies the validation bucket in its `CuratedBucket` output. Empty only
that bucket before deleting the validation stack. The disposable workgroup
can be removed with its query history. [Verified parity receipt](athena-parity.json)

To verify a separately authorized live setup, follow the steps below.

Observe a real capture, exact bytes/hash, operational state persistence,
Parquet partitions, DuckDB build, Athena build and `scripts/check_parity.py`.
The parity script checks every model count and aggregate NAV total and reports
Athena bytes scanned. It does not establish row-by-row identity. Verify the
OIDC role, SNS delivery, failed-capture alarm, scheduler DLQ and overdue heartbeat.
Record actual results before changing the progress ledger.

The deployed Lambda captures only. The nightly workflow downloads private raw
files, updates DuckDB, exports Parquet, builds both targets and updates incident
tickets. S3 stores private state; public Actions artifacts never contain it.
