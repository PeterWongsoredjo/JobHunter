{% set staging_models = [
    'stg_greenhouse', 'stg_lever', 'stg_ashby', 'stg_smartrecruiters',
    'stg_workable', 'stg_arbeitnow', 'stg_jsearch',
] %}

with postings as (
    {% for model in staging_models %}
    select * from {{ ref(model) }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

companies as (
    select *, {{ normalize_key('company') }} as company_key
    from {{ ref('stg_companies') }}
),

enriched as (
    select
        postings.source || ':' || postings.source_job_id as job_id,
        postings.source,
        postings.board,
        postings.source_job_id,
        postings.title,
        coalesce(board_company.company, postings.company) as company,
        {{ normalize_key('coalesce(board_company.company, postings.company)') }} as company_key,
        postings.location,
        postings.country,
        postings.is_remote,
        postings.experience_level,
        postings.description,
        postings.url,
        postings.posted_at,
        coalesce(board_company.known_sponsor, named_company.known_sponsor, false) as known_sponsor,
        case postings.source
            when 'arbeitnow' then 2
            when 'jsearch' then 3
            else 1
        end as source_rank,
        postings.extracted_date,
        postings.extracted_at
    from postings
    left join companies as board_company
        on board_company.source = postings.source
        and board_company.board = postings.board
    left join companies as named_company
        on postings.source in ('arbeitnow', 'jsearch')
        and named_company.company_key = {{ normalize_key('postings.company') }}
),

ranked as (
    select
        *,
        dense_rank() over (
            partition by
                extracted_date,
                coalesce(company_key, job_id),
                {{ normalize_key('title') }}
            order by source_rank
        ) as source_preference
    from enriched
)

select
    job_id,
    source,
    board,
    source_job_id,
    title,
    company,
    company_key,
    location,
    country,
    is_remote,
    experience_level,
    description,
    url,
    posted_at,
    known_sponsor,
    extracted_date,
    extracted_at
from ranked
where source_preference = 1
