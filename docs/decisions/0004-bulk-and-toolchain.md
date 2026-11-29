# Bulk persistence and isolated toolchains

Date: 29 November 2026. Status: implemented and locally verified.

A ten-day native profile spent about 120 of 127 seconds in Python import discovery while binding individual values. DuckDB now receives one bound JSON payload per insert call, expands it with `json_each`, and strictly casts to the registered schema. This removes per-cell optional-module probing and makes a batch a single atomic SQL statement. The existing SQLite fallback keeps its parameterized path.

This approach uses additional temporary JSON memory. It is appropriate for bounded daily files, currently limited to 20 MiB on capture. The benchmark covers up to 50,000 schemes and 1.3 million control results; larger workloads should measure peak memory and consider Arrow/streamed staging before raising limits.

Scheme-history additions are batched. Existing history closures remain explicit updates inside the capture transaction. Regression tests cover duplicate-key atomicity, nulls, Unicode, structured text, and caller rollback.

The installed dbt prerelease failed before parsing because it expected a private Click symbol. Stable dbt-core 1.11.17 resolves the CLI issue, but requires Click >=8.3. SAM 1.174.1 pins Click 8.1.8. The project and deployment CLI therefore use separate virtual environments; `pip check` must pass independently.

Reference: [DuckDB JSON table functions](https://www.duckdb.org/docs/current/data/json/json_functions).
