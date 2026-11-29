select run_id, change_type, scheme_code, before_value, after_value
from {{ source('operations', 'source_changes') }}
