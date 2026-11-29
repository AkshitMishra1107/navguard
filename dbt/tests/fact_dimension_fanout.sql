select f.fact_key
from {{ ref('fct_nav_snapshot') }} as f
left join {{ ref('dim_scheme') }} as s on f.scheme_code = s.scheme_code
left join {{ ref('dim_fund_house') }} as h on f.fund_house = h.fund_house
left join {{ ref('dim_category') }} as c on f.category_raw = c.category_raw
group by f.fact_key
having count(*) <> 1 or count(s.scheme_code) <> 1
    or count(h.fund_house) <> 1 or count(c.category_raw) <> 1
