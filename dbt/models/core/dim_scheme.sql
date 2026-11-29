with ranked as (
    select *, row_number() over (
        partition by scheme_code order by fetched_at desc, nav_date desc, line_number
    ) as observation_rank
    from {{ ref('stg_amfi_nav') }}
    where typed_valid = 1
)
select
    scheme_code, scheme_name_raw, scheme_name_clean, base_fund_name,
    fund_house, category_raw, category, scheme_type, plan_type, option_type,
    isin_payout_growth, isin_reinvestment,
    case when date_diff('day', nav_date, cast(substr(fetched_at, 1, 10) as date)) > 365
        then 'Dormant' else 'Active' end as scheme_status
from ranked
where observation_rank = 1
