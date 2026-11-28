select
    o.run_id,
    o.line_number,
    o.scheme_code,
    o.scheme_name_raw,
    o.scheme_name_clean,
    o.base_fund_name,
    o.fund_house,
    o.category_raw,
    o.scheme_type,
    o.category_group,
    o.category,
    o.plan_type,
    o.option_type,
    o.isin_payout_growth,
    o.isin_reinvestment,
    o.nav_raw,
    o.nav_date_raw,
    cast(o.nav as decimal(18, 4)) as nav,
    cast(o.nav_date as date) as nav_date,
    o.typed_valid,
    p.fetched_at,
    p.source_kind,
    p.published
from {{ source('operations', 'observations') }} as o
inner join {{ source('operations', 'pipeline_runs') }} as p
    on o.run_id = p.run_id
