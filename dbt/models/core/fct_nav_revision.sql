select
    run_id, scheme_code, cast(nav_date as date) as nav_date,
    cast(previous_nav as decimal(18, 4)) as previous_nav,
    cast(revised_nav as decimal(18, 4)) as revised_nav,
    previous_run_id
from {{ source('operations', 'nav_revisions') }}
