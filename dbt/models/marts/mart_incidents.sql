select
    incident_key, rule_id, scope, severity, dimension, status,
    first_seen, last_seen, resolved_at, occurrences, root_cause
from {{ source('operations', 'dq_incidents') }}
