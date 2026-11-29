select
    scheme_code, scheme_name, fund_house, category, base_fund_name, plan_type,
    cast(as_of as date) as as_of,
    horizon_days, observations, period_return, cagr,
    rolling_1y_median, rolling_1y_positive_share,
    trust_score, trust_band, low_trust_share, eligible, confidence_note, source_kind, notice
from {{ source('operations', 'analytics_metrics') }}
