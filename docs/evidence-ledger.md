# Evidence ledger

Run `python -m navguard evidence` to calculate counts from the selected private
warehouse. Always identify whether the dataset is live or synthetic.

| Claim | Source | Current admissible statement |
|---|---|---|
| Rule count | rulebook/rules.yml + validation.json | 42 defined; actual fixture coverage in validation report |
| Scheme rows per day | successful live pipeline_runs | Unmeasured; twelve fictional schemes in demo |
| Unattended reliability | successful live scheduled runs, consecutive calendar dates | Zero live days established |
| Real source incidents | closed reviewed source-change/source-error tickets | Zero established; injected drills are separate |
| Anomaly precision | 100 manually labeled flagged rows | Unmeasured |
| Reconciliation mismatch rate | reconciliation_results over configured reference universe | Demo result only; no independent live accuracy claim |
| Assistant performance | provider-specific evaluation CSV and raw responses | Local deterministic baseline measured; Gemini pending |
| AWS infrastructure | CloudFormation CREATE_COMPLETE and deployment-receipt.json | Private stack deployed in ap-south-1 with capture disabled; post-deploy service tests pending |
| AWS/dbt parity | saved parity.json and deployed workflow | Unverified |
| Native model SQL | native-model-verification.json | Fifteen model queries execute on small DuckDB hand fixtures with matching column names/types; seven singular checks pass. Full dbt lifecycle, snapshots and Athena are unverified |
| Native DuckDB regression | validation.json | Seventy-five tests pass with no skips, including native processing, migration and Parquet restoration; these are synthetic component fixtures |
| Local export/rebuild | docs/media/demo-evidence.json | All 15 SQLite tables match by row count and logical row-content digest on the recorded fictional fixture |
| Demonstration assets | docs/media/build-status.json | Three-minute narrated rendered-CLI video and nine-page review PDF; no native UI recording or Power BI export is implied |
| Reproduction time | independent stranger run | Not observed |
| Monthly cost | billing and Athena scan records | Not measured |

Current resume-safe wording: “Implemented a reproducible NAV governance
platform with 42 documented quality controls, replayable capture, incident
verification, trust-aware analytics and a static data catalog; tested against
clearly labeled synthetic fault fixtures.”

Cloud deployment may be described only with the disabled-capture scope recorded
in deployment-receipt.json. Production uptime, live source incidents, adapter
parity and Gemini accuracy still lack external acceptance evidence. Link the
repository, catalog and video only after they are actually published.
