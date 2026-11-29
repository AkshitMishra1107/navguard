select o.run_id,o.line_number
from {{ source('operations','observations') }} as o
left join {{ ref('stg_amfi_nav') }} as s on o.run_id=s.run_id and o.line_number=s.line_number
group by o.run_id,o.line_number
having count(s.run_id) <> 1
