# Test plan

`python scripts/verify.py` writes `docs/validation.json` and the rule coverage
matrix from actual test and subtest outcomes. Skips remain explicit.
It also writes `docs/native-model-verification.json` from observed native
subtests, including exact SQL source hashes and unexecuted lifecycle flags.

| Layer | Checks |
|---|---|
| Parser | Known layouts; header drift; field counts; category resets; raw nulls; invalid types; accounting |
| Controls | Baseline and injected fault for each rule; informational dormant classification; ISIN Luhn; zero exception; missing-evidence skips |
| Persistence | Byte/hash identity; idempotent replay; transactional failures; revisions; retained scheme history |
| Incidents | De-duplication; recurrence; consecutive pass closure; skipped evidence; accepted exception |
| Metrics | Hand-calculated return, sample volatility, drawdown, CAGR; low trust; incomplete and sparse history |
| Assistant | Approved read; row cap; write/hidden table/external function/recursive/multi-statement rejection; grounding; refusal; audit |
| Catalog | Live NAV/metric exclusion; private path exclusion; static bundle generation |
| Historical | Inclusive 90-day request chunks; strict reference layout and types |
| Lambda/IaC | Byte-preserving S3 writes and alert on failure using mocks; YAML syntax; generated Glue schema |
| DuckDB | Real engine and partitioned Parquet round-trip; skipped when dependency unavailable |
| dbt / Athena | CI dbt build and docs; model contracts; relationships; join fanout; source/core reconciliation; explicit cloud parity script |
| Native model SQL components | Execute all fifteen queries without SQL rewrites on DuckDB hand fixtures; verify column names/types, seven singular checks, revisions, rankings, aligned plan windows and injected join duplicates |

No mocked AWS test establishes a clean deployment. No synthetic incident
establishes a real upstream issue. The local evaluation is a deterministic
baseline, not model intelligence. A failed browser connection prevented
visual screenshot verification in this session.

Before a public release, complete a clean DuckDB/dbt run with installed
dependencies, a clean SAM validation/deployment, both target builds, a browser
review at desktop/mobile sizes, native Power BI open/refresh/export, and an
independent stranger reproduction. These are external acceptance checks.
