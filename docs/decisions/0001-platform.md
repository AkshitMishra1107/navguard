# ADR 0001 — Small, portable governed platform

Status: implemented in source; cloud deployment unverified. Role: data engineer.

| Component | Choice and reason | Alternative considered |
|---|---|---|
| Scheduler | EventBridge Scheduler for two captures and an independent heartbeat | Airflow is unnecessary at this volume |
| Capture | Small Python Lambda with managed boto3; no pandas transform in the function | Large data layer increases packaging without helping byte capture |
| Transform | Scheduled Python processing with private DuckDB state in S3 | A long-lived server adds operational overhead |
| Storage | Private immutable raw plus Parquet; versioning supports recovery | RDS is unnecessary for this reference-data workload |
| Query | Athena with projected observation partitions and scan cutoff | Crawlers add a dependency for a known schema |
| Models | Same dbt SQL for DuckDB and Athena; contracts and tests | Loose, undocumented transformation queries |
| Quality | Rulebook-dispatched Python controls and explicit skip semantics | A large quality framework before simple controls are proven |
| Incidents | Stable local incident keys and explicit GitHub synchronization | Duplicate tickets from every daily failure |
| CI/deploy | GitHub Actions and repository-scoped OIDC | Stored long-lived AWS keys |
| BI/catalog | Native Power BI source plus standalone static catalog | A hosted database behind a portfolio website |
| Assistant | Private optional Gemini and isolated read-only mart snapshots | Public unrestricted generated SQL |

The Lambda captures only; this is an intentional adaptation of the supplied
plan's AWS SDK for pandas layer. Athena consumes Parquet generated later by
DuckDB, with schema definitions generated from the same table registry.

The offline SQLite fallback is a verification aid, not a substitution for
the unverified DuckDB/Athena acceptance gate.
