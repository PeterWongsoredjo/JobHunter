{{ config(materialized='incremental', unique_key='job_id', on_schema_change='fail') }}

{% set job_columns = [
    'job_id', 'source', 'board', 'source_job_id', 'title', 'company', 'company_key',
    'location', 'country', 'is_remote', 'role_category', 'seniority', 'location_group',
    'sponsorship', 'known_sponsor', 'description', 'url', 'posted_at', 'first_seen', 'last_seen',
] %}

with classified as (
    select * from {{ ref('int_jobs_classified') }}
    {% if is_incremental() %}
    where extracted_date >= (select max(last_seen) from {{ this }})
    {% endif %}
),

latest_day as (
    select max(extracted_date) as day
    from {{ ref('int_jobs_classified') }}
),

boards_on_latest_day as (
    select distinct source, board
    from {{ ref('int_jobs_classified') }}
    where extracted_date = (select day from latest_day)
),

sightings as (
    select
        job_id,
        min(extracted_date) as first_seen,
        max(extracted_date) as last_seen
    from classified
    group by job_id
),

latest_versions as (
    select distinct on (job_id) *
    from classified
    order by job_id, extracted_date desc
),

seen_in_batch as (
    select
        latest_versions.job_id,
        latest_versions.source,
        latest_versions.board,
        latest_versions.source_job_id,
        latest_versions.title,
        latest_versions.company,
        latest_versions.company_key,
        latest_versions.location,
        latest_versions.country,
        latest_versions.is_remote,
        latest_versions.role_category,
        latest_versions.seniority,
        latest_versions.location_group,
        latest_versions.sponsorship,
        latest_versions.known_sponsor,
        latest_versions.description,
        latest_versions.url,
        latest_versions.posted_at,
        {% if is_incremental() %}
        coalesce(existing.first_seen, sightings.first_seen) as first_seen,
        {% else %}
        sightings.first_seen,
        {% endif %}
        sightings.last_seen
    from latest_versions
    inner join sightings on sightings.job_id = latest_versions.job_id
    {% if is_incremental() %}
    left join {{ this }} as existing on existing.job_id = latest_versions.job_id
    {% endif %}
),

jobs as (
    select {{ job_columns | join(', ') }} from seen_in_batch
    {% if is_incremental() %}
    union all
    select {{ job_columns | join(', ') }}
    from {{ this }}
    where is_active
        and job_id not in (select job_id from seen_in_batch)
    {% endif %}
)

select
    jobs.*,
    jobs.last_seen = latest_day.day
        or (jobs.source, jobs.board) not in (select source, board from boards_on_latest_day)
        as is_active
from jobs
cross join latest_day
