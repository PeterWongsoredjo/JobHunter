with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'jsearch'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'job_title' as title,
        payload ->> 'employer_name' as company,
        nullif(payload ->> 'job_location', '') as location,
        upper(nullif(payload ->> 'job_country', '')) as country,
        coalesce((payload ->> 'job_is_remote')::boolean, false) as is_remote,
        null::text as experience_level,
        payload ->> 'job_description' as description,
        payload ->> 'job_apply_link' as url,
        (payload ->> 'job_posted_at_datetime_utc')::timestamptz as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
