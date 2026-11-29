select
    s.run_id, s.scheme_code, s.trust_score, s.trust_band,
    s.rule_coverage, s.dimension_coverage, s.applicable_rules, s.skipped_rules,
    p.fetched_at, p.source_kind
from {{ source('operations', 'scheme_trust') }} as s
inner join {{ source('operations', 'pipeline_runs') }} as p on s.run_id = p.run_id
