select s.run_id,s.scheme_code
from {{ source('operations','scheme_trust') }} as s
left join {{ ref('mart_dq_scheme_trust') }} as m on s.run_id=m.run_id and s.scheme_code=m.scheme_code
group by s.run_id,s.scheme_code
having count(m.run_id) <> 1
