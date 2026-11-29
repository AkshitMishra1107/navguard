select p.run_id
from {{ source('operations','pipeline_runs') }} as p
left join {{ ref('mart_dq_scorecard_daily') }} as m on p.run_id=m.run_id
group by p.run_id
having count(m.run_id) <> 1
