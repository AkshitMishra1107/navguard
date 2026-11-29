# Data dictionary and metric conventions

| Object | Grain / key | Meaning |
|---|---|---|
| pipeline_runs | run_id | One observed capture and its processing/publication outcome |
| observations / stg_amfi_nav | run_id, line_number | Parsed row, raw fields and derived fields |
| rejected_rows | run_id, line_number | Structurally unparseable row and reason code |
| dim_scheme | scheme_code | Most recently observed valid scheme attributes |
| scheme_history | scheme_code, valid_from | Retained attribute versions with closed intervals |
| fct_nav_snapshot | scheme_code, nav_date, run_id | Accepted unique source observation |
| fct_nav_revision | run_id, scheme_code, nav_date | Old and revised NAV for the same valuation date |
| dq_results | run_id, rule_id, scope | Pass, fail or skipped evidence |
| scheme_trust | run_id, scheme_code | Weighted score and measured evidence coverage |
| analytics_metrics | scheme_code, as_of, horizon_days | Return/risk window with trust and eligibility |

`typed_valid=0` rows remain visible in staging and are excluded from facts.
An exact duplicate retains one factual grain; both original staging lines
remain visible and fail uniqueness controls. The source-to-core reconciliation
compares accepted unique grains by fund house and category. The source-to-staging
identity includes headers, headings, parsed rows and structural rejects.

For dimension d, p(d) is passed/applicable controls. Trust is
`100 × sum(weight(d) × p(d)) / sum(measured weights)`. Skipped checks are
unmeasured, never passed. Coverage accompanies the score. High is at least 95,
Medium at least 80, and Low below 80. Window trust is the minimum observed trust,
including controls for invalid/quarantined data excluded from the NAV series.

Growth, open-ended Direct/Regular plans form the return universe. NAV-based
performance excludes IDCW and Bonus because distributions alter NAV. Dormant
and removed schemes remain in history; absence from the latest file prevents
entry into current rankings.

| Metric | Formula / convention |
|---|---|
| Period return | last_NAV / start_NAV − 1 |
| CAGR | (last_NAV / start_NAV)^(365 / actual_days) − 1, only beyond one year |
| Volatility | sample stdev(daily returns) × sqrt(252) |
| Maximum drawdown | minimum(NAV / running maximum NAV − 1) |
| Rolling-year median | median of available 365-day window returns |
| Positive windows | share of valid rolling-year returns above zero |
| Category percentile | percent_rank within eligible category/horizon, higher return higher percentile |
| Direct/Regular gap | paired difference with identical observation-date fingerprints and window endpoints |

A target may use the last prior observation within four calendar days for
weekends/holidays. Gaps beyond four days invalidate daily volatility and ranking.
The holiday list and category freshness windows are configurable and provisional.
Robust outlier z uses Growth peers with the same actual valuation date, a prior
NAV within four days, at least five peers and category-specific MAD floors.
False-positive precision requires manual labels; no precision is claimed yet.

For information only; not investment advice. Taxes, exit loads and benchmarks
are excluded. No guarantee about a scheme or fund house follows from a source
quality observation.
