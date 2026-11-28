select
    scheme_code, cast(as_of as date) as as_of, horizon_days,
    annualized_volatility, max_drawdown, trust_score, trust_band,
    eligible, confidence_note, source_kind, notice
from {{ source('operations', 'analytics_metrics') }}
