select distinct
    nav_date,
    cast(extract(year from nav_date) as bigint) as year_number,
    cast(extract(month from nav_date) as bigint) as month_number,
    cast(extract(day from nav_date) as bigint) as day_number
from {{ ref('stg_amfi_nav') }}
where nav_date is not null
