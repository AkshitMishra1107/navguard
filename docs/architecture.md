# Architecture

The same Python pipeline captures, parses and evaluates local files and cloud
downloads. Its operational tables are the canonical evidence. dbt applies
documented, contract-enforced models to those tables locally, or to their
private Parquet exports on Athena.

```mermaid
flowchart TD
    A[AMFI source] --> B[Capture Lambda]
    B --> C[Private immutable S3 raw]
    C --> D[Scheduled Python processing]
    E[Synthetic fixtures] --> F[Local warehouse]
    D --> F
    F --> G[Controls and incident state]
    F --> H[Partitioned Parquet]
    F --> I[dbt on DuckDB]
    H --> J[dbt on Athena]
    I --> K[Governed marts]
    J --> K
    G --> L[GitHub Issues and SNS]
    K --> M[Private analytics and assistant]
    K --> N[Static metadata catalog]
```

## Execution and publication boundaries

The Lambda captures bytes only and uses the managed boto3 runtime. GitHub
Actions performs transformations so the Lambda bundle stays small. There is
no Spark cluster, crawler, NAT gateway or public database. A second capture
schedule and an independent hourly heartbeat cover late updates and missed runs.

Private state in S3 persists the DuckDB warehouse across Actions runners.
Workflow concurrency serializes state changes. S3 versioning retains a recovery
path. Only a complete nightly build and parity check advances the cloud heartbeat.
The initial schedule is provisional until the three-day source profile exists.

Local DuckDB and Athena consume the same dbt model files. Athena source tables
are generated from the Python warehouse schema. Observations are partitioned
by capture date, with partition projection; other operational tables are full
snapshots. Schema contracts name and type every model column. dbt snapshot
`dim_scheme_history` records operational changes, while `scheme_history` also
retains metadata transitions during a chronological raw-file rebuild.

The SQLite fallback exists for offline verification when dependencies cannot
be installed. It exercises the Python pipeline, metrics, incidents and site;
it cannot execute dbt or establish DuckDB/Athena parity.

## Assistant boundary

Retrieval reads a fixed set of repository governance files, never `.env` or raw
files. Generated SQL runs against an isolated temporary SQLite snapshot of
the referenced approved marts. SQLite parses the statement; a read-only authorizer denies
writes, unapproved tables, recursion and external functions. The engine enforces
a 100-row limit and a three-second execution budget. Questions, SQL and result
sizes are audited. Gemini is a private CLI option; the public site has no API key.

## Provenance

`run_id` links raw bytes, metadata, observations, controls, scores and incidents.
`scheme_code` is the natural business key. NAV facts use the hash of scheme,
valuation date and run. Capture time and valuation date remain distinct. Raw
names and labels are retained alongside inferred classifications. Source
category changes are logged separately from breaking header changes.

Design reference: [BCBS 239 principles](https://www.bis.org/publ/bcbs239.htm).
This project draws on accuracy, completeness, timeliness and ownership ideas
and does not claim regulatory compliance.

