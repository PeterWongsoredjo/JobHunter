with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'ashby'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'title' as title,
        null::text as company,
        payload ->> 'location' as location,
        null::text as country,
        coalesce(
            payload ->> 'workplaceType' ilike 'remote',
            (payload ->> 'isRemote')::boolean,
            payload ->> 'location' ilike '%remote%',
            false
        ) as is_remote,
        null::text as experience_level,
        payload ->> 'descriptionPlain' as description,
        payload ->> 'jobUrl' as url,
        (payload ->> 'publishedAt')::timestamptz as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
