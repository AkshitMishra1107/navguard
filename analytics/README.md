# Analytics library

`src/navguard/analytics.py` computes Growth-only horizon return, CAGR, sample
volatility, drawdown and rolling-year statistics with fixture-tested formulas.
dbt publishes contract-enforced mart tables over those computed outputs.
The same metric outputs are exported for Athena, rather than implementing a
second divergent formula library in cloud SQL.

Unsupported histories produce null metrics and ineligible rankings. Window
trust includes quality results for quarantined observations. Direct/Regular
pairing requires the same observation dates and endpoints. See the dictionary
and tests for conventions and limitations. These are NAV-only informational
analytics, excluding tax, exit loads, distributions and benchmarks.
