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
| AWS infrastructure | deployment-receipt.json and aws-verification.json | Private stack deployed in ap-south-1 with capture disabled; all 19 post-deployment service checks passed |
| AWS/dbt parity | saved parity.json and deployed workflow | Unverified |
| Native dbt lifecycle | local-acceptance.json | Fifteen models, 35 data tests and a snapshot execute on the 100-capture DuckDB fixture; repeated model content and changed/unchanged SCD history pass. Athena remains separate |
| Native DuckDB regression | validation.json | Eighty-six tests pass with no skips, including native processing, migration, atomic bulk insertion, safe publication, cloud-state error handling and restoration |
| Local export/rebuild | docs/media/demo-evidence.json | All 15 SQLite tables match by row count and logical row-content digest on the recorded fictional fixture |
| CLI demonstration assets | docs/media/build-status.json | Three-minute narrated rendered-CLI video and nine-page review PDF |
| Scale | benchmark.json | 50,000 synthetic schemes and 1,300,016 quality results in about 105 seconds on the recorded Windows machine; not distributed scale |
| Real-source compatibility | real-source-verification.json | One official AMFI response: 14,464 parsed rows, 22 quarantined lines, complete accounting; no raw data retained or accuracy/history claim |
| Native recovery | local-acceptance.json | All 15 operational tables match by logical content after CSV, JSONL and Parquet restoration; partitioned export row counts reconcile |
| Catalog | ui-verification.json | Offline desktop interactions; published mobile navigation and layout at 320 and 390 pixels; grounded rule response |
| Power BI Desktop | ui-verification.json | Five populated pages, successful model refresh, working fund slicer, native PBIX and five-page PDF |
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
