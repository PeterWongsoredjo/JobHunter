with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'greenhouse'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'title' as title,
        payload ->> 'company_name' as company,
        payload -> 'location' ->> 'name' as location,
        null::text as country,
        coalesce(payload -> 'location' ->> 'name' ilike '%remote%', false) as is_remote,
        null::text as experience_level,
        {{ clean_html("payload ->> 'content'") }} as description,
        payload ->> 'absolute_url' as url,
        (payload ->> 'first_published')::timestamptz as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
