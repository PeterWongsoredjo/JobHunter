with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'workable'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'title' as title,
        null::text as company,
        concat_ws(', ', nullif(payload ->> 'city', ''), nullif(payload ->> 'country', '')) as location,
        upper(nullif(payload -> 'locations' -> 0 ->> 'countryCode', '')) as country,
        coalesce((payload ->> 'telecommuting')::boolean, false) as is_remote,
        nullif(payload ->> 'experience', '') as experience_level,
        {{ clean_html("payload ->> 'description'") }} as description,
        payload ->> 'url' as url,
        (payload ->> 'published_on')::timestamptz as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
