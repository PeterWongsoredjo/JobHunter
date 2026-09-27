with jobs as (
    select * from {{ ref('int_jobs_unioned') }}
),

latest_versions as (
    select distinct on (job_id)
        job_id,
        title,
        location,
        experience_level,
        description
    from jobs
    order by job_id, extracted_date desc
),

rules as (
    select * from {{ ref('classification_rules') }}
),

matches as (
    select
        matched.job_id,
        rules.dimension,
        rules.label,
        rules.priority
    from rules
    cross join lateral (
        select latest_versions.job_id
        from latest_versions
        where (
            case rules.field
                when 'title' then latest_versions.title
                when 'location' then latest_versions.location
                when 'experience' then latest_versions.experience_level
                when 'description' then latest_versions.description
            end
        ) ~* rules.pattern
        offset 0
    ) as matched
),

best_match as (
    select distinct on (job_id, dimension)
        job_id,
        dimension,
        label
    from matches
    order by job_id, dimension, priority
),

labels as (
    select
        job_id,
        max(label) filter (where dimension = 'role') as role_label,
        max(label) filter (where dimension = 'seniority') as seniority_label,
        max(label) filter (where dimension = 'location') as location_label,
        max(label) filter (where dimension = 'country') as country_label,
        max(label) filter (where dimension = 'sponsorship') as sponsorship_label
    from best_match
    group by job_id
)

select
    jobs.job_id,
    jobs.source,
    jobs.board,
    jobs.source_job_id,
    jobs.title,
    jobs.company,
    jobs.company_key,
    jobs.location,
    coalesce(jobs.country, labels.country_label) as country,
    jobs.is_remote,
    coalesce(labels.role_label, 'other') as role_category,
    coalesce(labels.seniority_label, 'other') as seniority,
    case
        when coalesce(jobs.country, labels.country_label) = 'ID'
            or labels.location_label = 'indonesia' then 'indonesia'
        when jobs.is_remote or labels.location_label = 'remote' then 'remote'
        else 'abroad'
    end as location_group,
    coalesce(labels.sponsorship_label, 'unknown') as sponsorship,
    jobs.known_sponsor,
    jobs.description,
    jobs.url,
    jobs.posted_at,
    jobs.extracted_date,
    jobs.extracted_at
from jobs
left join labels
    on labels.job_id = jobs.job_id
