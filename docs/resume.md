# Resume and interview notes

**NAVGuard — Python, SQL, DuckDB, dbt, AWS SAM, GitHub Actions, Power BI**

- Built a governed NAV pipeline with 42 quality controls, immutable capture/replay, correction lineage, incident recovery and trust-aware analytics across 15 dbt models.
- Ran the same dbt project on DuckDB and AWS Athena. Both builds passed 35 data tests, and all 15 model counts and the exact aggregate NAV matched on 100 fictional captures.
- Validated a 50,000-scheme synthetic batch producing 1.3 million quality results; verified repeatable dbt/SCD behavior and content-matching restoration of 15 tables from CSV, JSONL and Parquet.
- Automated Linux and Windows checks and deployed an interactive public catalog with GitHub Actions. Built and verified a five-page Power BI dashboard against the project’s demonstration data.

The 50,000-scheme synthetic benchmark ran on one machine. The official-source parser check covered one response. [Repository](https://github.com/AkshitMishra1107/navguard) · [Catalog](https://akshitmishra1107.github.io/navguard/) · [Power BI release](https://github.com/AkshitMishra1107/navguard/releases/tag/v0.1.1)

Be ready to demonstrate a deliberately corrupted capture, its quarantine/incident, its per-NAV evidence trail, the eligibility change, and a clean restoration. Explain why missing evidence remains skipped and why synthetic tests do not establish production uptime or investment accuracy.

Open evidence includes 60 operating days, independent incident precision and production reliability. Gemini results describe the combined assistant on its fixed development set.
