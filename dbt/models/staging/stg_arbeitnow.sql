with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'arbeitnow'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'title' as title,
        payload ->> 'company_name' as company,
        nullif(payload ->> 'location', '') as location,
        null::text as country,
        coalesce((payload ->> 'remote')::boolean, false) as is_remote,
        null::text as experience_level,
        {{ clean_html("payload ->> 'description'") }} as description,
        payload ->> 'url' as url,
        to_timestamp((payload ->> 'created_at')::bigint) as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
