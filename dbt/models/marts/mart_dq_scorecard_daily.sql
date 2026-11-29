with controls as (
    select
        run_id,
        cast(sum(case when status = 'pass' then 1 else 0 end) as bigint) as passed_checks,
        cast(sum(case when status = 'fail' then 1 else 0 end) as bigint) as failed_checks,
        cast(sum(case when status = 'skipped' then 1 else 0 end) as bigint) as skipped_checks
    from {{ source('operations', 'dq_results') }}
    group by run_id
), scores as (
    select run_id, avg(trust_score) as trust_score, avg(rule_coverage) as rule_coverage
    from {{ ref('mart_dq_scheme_trust') }}
    group by run_id
)
select
    p.run_id, p.fetched_at, p.source_kind, p.status, p.rows_loaded, p.rows_rejected, p.published,
    c.passed_checks, c.failed_checks, c.skipped_checks, s.trust_score, s.rule_coverage
from {{ source('operations', 'pipeline_runs') }} as p
left join controls as c on p.run_id = c.run_id
left join scores as s on p.run_id = s.run_id
