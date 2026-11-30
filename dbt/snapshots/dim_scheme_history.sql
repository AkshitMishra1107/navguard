{% snapshot dim_scheme_history %}
{{ config(
    target_schema=env_var('NAVGUARD_ATHENA_SNAPSHOT_SCHEMA', 'navguard_snapshots')
        if target.type == 'athena' else 'navguard_snapshots',
    unique_key='scheme_code',
    strategy='check',
    check_cols=['scheme_name_raw', 'fund_house', 'category_raw', 'plan_type',
                'option_type', 'isin_payout_growth', 'isin_reinvestment', 'scheme_status']
) }}
select * from {{ ref('dim_scheme') }}
{% endsnapshot %}
