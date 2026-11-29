# AWS expiry and continuity

The account expiry date is unknown. Confirm it in the account's credits/billing
view and add it to the private operational checklist; do not infer it from a
free-tier duration.

| Time before expiry | Action and evidence |
|---|---|
| Six weeks | Finish capture, Athena tables, dual dbt builds, incident automation and cost measurement |
| Four weeks | Freeze features; privately export raw, metadata, DuckDB, Parquet, marts and dbt artifacts; record demo |
| Three weeks | Rebuild into a fresh local DuckDB database without AWS; compare counts and NAV totals |
| Two weeks | Decide about continued paid operation using the actual cost report |
| One week | Final export and recovery check; disable schedules; inventory retained resources and billing |
| After closure | Keep local rebuild, fictional catalog and documented evidence; describe cloud experience in past tense |

`navguard export --format csv` produces portable operational tables and an
evidence ledger. `--format parquet` requires DuckDB and writes real Parquet.
Raw files and their adjacent JSON metadata are separately copied to private
storage with hashes. Replay supports relocated captures by resolving each
metadata file's adjacent text file.

Exports include a checksummed manifest. Restore into an empty destination with
`python -m navguard --data-dir data/restored restore exports`. CSV preserves
nulls with `\N` and escapes leading backslashes; JSONL preserves types directly.
All checksums, column sets and row counts are verified before committing a
restore. A restore preserves historical records; a raw-file replay is labeled
`replay` and does not manufacture unattended operating history.

The S3 resources have Retain policies to protect evidence during stack deletion.
Deleting the stack therefore does not empty the buckets or end their storage
charges. Review retention, recover the exports, then remove retained resources
through an explicit teardown operation. Also review SNS subscriptions, OIDC
roles/providers, budget resources and any query results.

Optional continuation on GitHub still needs permitted data storage and a
durable private state location. Do not use public Git history or public
workflow artifacts to retain raw AMFI data. A static fictional catalog can
remain public without AWS.
