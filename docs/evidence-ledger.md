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
| Assistant performance | eval-report.md and published case scores | Local baseline 48/48 on the fixed set; Gemini 3.5 Flash-Lite scored 79/144 across three prompts |
| AWS infrastructure | deployment-receipt.json and aws-verification.json | Private stack deployed in ap-south-1 with capture disabled; all 19 post-deployment service checks passed |
| AWS/dbt parity | athena-parity.json | DuckDB and Athena each built 15 models and one snapshot with 35 tests passing; all model counts and exact summed NAV matched |
| Native dbt lifecycle | local-acceptance.json | Fifteen models, 35 data tests and a snapshot execute on the 100-capture DuckDB fixture; repeated model content and changed/unchanged SCD history pass. Athena remains separate |
| Native DuckDB regression | validation.json | Eighty-six tests pass with no skips, including native processing, migration, atomic bulk insertion, safe publication, cloud-state error handling and restoration |
| Local export/rebuild | docs/media/demo-evidence.json | All 15 SQLite tables match by row count and logical row-content digest on the recorded fictional fixture |
| CLI demonstration assets | docs/media/build-status.json | Three-minute narrated rendered-CLI video and nine-page review PDF |
| Scale | benchmark.json | 50,000 synthetic schemes and 1,300,016 quality results in about 105 seconds on the recorded Windows machine; not distributed scale |
| Real-source compatibility | real-source-verification.json | One official AMFI response: 14,464 parsed rows, 22 quarantined lines, complete accounting; no raw data retained or accuracy/history claim |
| Native recovery | local-acceptance.json | All 15 operational tables match by logical content after CSV, JSONL and Parquet restoration; partitioned export row counts reconcile |
| Catalog | ui-verification.json | Offline desktop interactions; published mobile navigation and layout at 320 and 390 pixels; grounded rule response |
| Power BI Desktop | ui-verification.json | Five populated pages, successful model refresh, working fund slicer, native PBIX and five-page PDF |
| Power BI and Athena | ui-verification.json | One-row SQL probe imported into the Source health table via the official Windows Athena ODBC driver |
| Reproduction | clean-reproduction.json | Fresh public v0.2.0 checkout and Python environment passed all 15 acceptance checks; independent human run pending |
| Monthly cost | cost-report.md and athena-parity.json | Validation recorded 541,761 scanned bytes across 158 queries. AWS confirmed that the billing tag was active on 30 November 2026. Project spend remains unmeasured. |

Current resume-safe wording: “Implemented a reproducible NAV governance
platform with 42 documented quality controls, replayable capture, incident
verification, trust-aware analytics and a static data catalog; tested against
clearly labeled synthetic fault fixtures.”

Describe cloud deployment within the disabled-capture scope in
`aws-verification.json`. Production uptime and live source incidents remain
unmeasured. The parity and assistant receipts document the fictional fixtures and
the exact checks performed.
