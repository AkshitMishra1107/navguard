select direct_code, as_of, horizon_days
from {{ ref('mart_direct_regular_gap') }}
group by direct_code, as_of, horizon_days
having count(*) > 1
