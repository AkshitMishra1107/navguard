with expected as (
    select run_id, fund_house, category_raw, count(*) as expected_count
    from {{ ref('stg_amfi_nav') }}
    where typed_valid = 1
    group by run_id, fund_house, category_raw
), actual as (
    select run_id, fund_house, category_raw, count(*) as actual_count
    from {{ ref('fct_nav_snapshot') }}
    group by run_id, fund_house, category_raw
)
select e.*
from expected as e
left join actual as a
    on e.run_id = a.run_id and e.fund_house = a.fund_house and e.category_raw = a.category_raw
where a.actual_count is null or e.expected_count <> a.actual_count
