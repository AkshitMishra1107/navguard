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
| Gemini | Private CLI or 144-question evaluation | Encrypted local key; at most three attempts per HTTP request; no hosted endpoint | Key configured; execution blocked by automatic review |

Before enabling the stack, price these assumptions in the AWS Pricing
Calculator for ap-south-1 and record the estimate and account credit expiry.
After one week, replace assumptions with billed storage, request counts,
Lambda duration and Athena bytes scanned from `parity.json`. Recheck monthly.
Avoid a NAT gateway, Spark/Glue jobs and a relational database for this volume.

Official references: [AWS calculator](https://calculator.aws/),
[Lambda pricing](https://aws.amazon.com/lambda/pricing/),
[Athena pricing](https://aws.amazon.com/athena/pricing/),
[S3 pricing](https://aws.amazon.com/s3/pricing/).
