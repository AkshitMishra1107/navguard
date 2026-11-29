select
    {{ fact_key(['s.scheme_code', 's.nav_date', 's.run_id']) }} as fact_key,
    s.scheme_code,
    s.nav_date,
    s.run_id,
    s.nav,
    s.fetched_at,
    s.fund_house,
    s.category_raw,
    s.source_kind,
    s.published,
    min(s.fetched_at) over (partition by s.scheme_code, s.nav_date) as first_seen_at,
    max(s.fetched_at) over (partition by s.scheme_code, s.nav_date) as latest_seen_at
from {{ ref('stg_amfi_nav') }} as s
where s.typed_valid = 1
