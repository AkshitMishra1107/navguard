select
    scheme_code, scheme_name, category, as_of, horizon_days,
    period_return, cagr, trust_score, trust_band, source_kind, notice,
    percent_rank() over (
        partition by category, horizon_days order by period_return
    ) as category_percentile
from {{ ref('mart_fund_returns') }}
where eligible = 1
