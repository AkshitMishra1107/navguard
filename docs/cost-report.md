# Cost report

The private AWS stack was deployed on 29 November 2026 with all capture
schedules disabled. Actual project spend is unmeasured. The **USD 5 monthly budget** is an initial
notification threshold, not a cost estimate or a spending cap.

| Service | Workload assumption | Cost control | Actual |
|---|---|---|---|
| Lambda | Two captures/day plus hourly heartbeat when enabled, 256 MB | Optional reservation of 1; omitted for the current quota of 10; 120-second timeout | Not measured |
| S3 | Raw files, operational state, partitioned Parquet | Version lifecycle; no public access; 7-day query-result retention | Not measured |
| Athena | Two nightly dbt builds and parity query | Parquet, projected date partitions, 1 GB/query scan cutoff | Not measured |
| Glue catalog | Fixed metadata tables; no crawlers | Schema generated from code | Not measured |
| EventBridge Scheduler | Three small schedules | Disabled until explicitly enabled | Not measured |
| CloudWatch/SNS/SQS | Short logs, failure/heartbeat notifications, DLQ | 14-day log retention; small metadata alerts | Not measured |
| GitHub Actions/Pages | CI and processing | Timeout/concurrency limits; no raw artifacts | Check account limits |
| Gemini | Private CLI or 144-case evaluation | Encrypted local key, request pacing and at most three attempts per HTTP request | Completed all 144 cases with 3.5 Flash-Lite |

## Isolated validation estimate

The local rehearsal exported 114 Parquet files totaling 784,740 bytes across
15 tables. The validation workgroup uses a 100 MB per-query cutoff. If 100
queries each scan 100 MB at the USD 5 per TB example rate, scans total about
USD 0.05. This planning scenario excludes S3 requests, storage, Glue and taxes.
Use the regional calculator and actual Athena statistics for the billed amount.

The recorded validation workgroup processed 158 successful queries across both
attempts and reported 541,761 scanned bytes. The parity query alone scanned
3,433 bytes. These figures measure scans. AWS billing rounds scans and also
accounts for storage and requests. [Query statistics](athena-parity.json)

On 30 November 2026, AWS confirmed that the account-wide `Project` billing
key was active. The stack uses the value `NAVGuard`. A Cost Explorer query
filtered to `Project=NAVGuard` for 29 November UTC returned a single estimated
period with no attributed spend. That period preceded activation. A project
billing total requires usage after activation and a subsequent billing refresh.
[AWS cost allocation tags](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/activating-tags.html)
[Cost Explorer refresh timing](https://docs.aws.amazon.com/cost-management/latest/userguide/ce-enable.html)

Before enabling the stack, price these assumptions in the AWS Pricing
Calculator for ap-south-1 and record the estimate and account credit expiry.
After one week, replace assumptions with billed storage, request counts,
Lambda duration and Athena bytes scanned from `parity.json`. Recheck monthly.
Avoid a NAT gateway, Spark/Glue jobs and a relational database for this volume.

Official references: [AWS calculator](https://calculator.aws/),
[Lambda pricing](https://aws.amazon.com/lambda/pricing/),
[Athena pricing](https://aws.amazon.com/athena/pricing/),
[S3 pricing](https://aws.amazon.com/s3/pricing/).
