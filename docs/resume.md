# Resume and interview notes

**NAVGuard — Python, SQL, DuckDB, dbt, AWS SAM, GitHub Actions, Power BI**

- Built a governed NAV pipeline with 42 quality controls, immutable capture/replay, correction lineage, incident recovery and trust-aware analytics across 15 dbt models.
- Validated a 50,000-scheme synthetic batch producing 1.3 million quality results; verified repeatable dbt/SCD behavior and content-matching restoration of 15 tables from CSV, JSONL and Parquet.

Use repository and demo links only after publication succeeds. Describe CI/CD as configured until the hosted run is observed green. Describe the 50,000-scheme result as a synthetic benchmark on one machine. The official-source parser check is one response, not a historical live archive.

Be ready to demonstrate a deliberately corrupted capture, its quarantine/incident, its per-NAV evidence trail, the eligibility change, and a clean restoration. Explain why missing evidence remains skipped and why synthetic tests do not establish production uptime or investment accuracy.

Do not claim 60 operating days, independent incident precision, Athena parity, Gemini accuracy, native Power BI acceptance or production reliability without their corresponding receipts.
