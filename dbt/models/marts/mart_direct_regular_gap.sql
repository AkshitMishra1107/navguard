with qualified as (
    select base_fund_name, fund_house, as_of, horizon_days
    from {{ source('operations', 'analytics_metrics') }}
    where eligible = 1
    group by base_fund_name, fund_house, as_of, horizon_days
    having sum(case when plan_type = 'Direct' then 1 else 0 end) = 1
        and sum(case when plan_type = 'Regular' then 1 else 0 end) = 1
)
select
    d.base_fund_name,
    d.fund_house,
    d.category,
    cast(d.as_of as date) as as_of,
    d.horizon_days,
    d.scheme_code as direct_code,
    r.scheme_code as regular_code,
    d.period_return - r.period_return as period_return_gap,
    d.cagr - r.cagr as cagr_gap,
    case when d.trust_score < r.trust_score then d.trust_score else r.trust_score end as trust_score,
    d.notice
from {{ source('operations', 'analytics_metrics') }} as d
inner join {{ source('operations', 'analytics_metrics') }} as r
    on d.base_fund_name = r.base_fund_name and d.fund_house = r.fund_house
    and d.as_of = r.as_of and d.horizon_days = r.horizon_days
    and d.history_fingerprint = r.history_fingerprint
    and d.window_start = r.window_start and d.window_end = r.window_end
inner join qualified as q
    on d.base_fund_name = q.base_fund_name and d.fund_house = q.fund_house
    and d.as_of = q.as_of and d.horizon_days = q.horizon_days
where d.plan_type = 'Direct' and r.plan_type = 'Regular'
    and d.eligible = 1 and r.eligible = 1
