{% set run_date = var('run_date', none) %}

select 1 as missing_data
where not exists (
    select 1
    from {{ ref('fct_jobs') }}
    where last_seen = {% if run_date %}'{{ run_date }}'::date{% else %}(now() at time zone 'Asia/Jakarta')::date{% endif %}
)
