with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'lever'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'text' as title,
        null::text as company,
        payload -> 'categories' ->> 'location' as location,
        upper(nullif(payload ->> 'country', '')) as country,
        coalesce(payload ->> 'workplaceType' = 'remote', false) as is_remote,
        null::text as experience_level,
        concat_ws(
            ' ',
            payload ->> 'descriptionPlain',
            (
                select string_agg(
                    concat_ws(' ', item ->> 'text', {{ clean_html("item ->> 'content'") }}), ' '
                )
                from jsonb_array_elements(payload -> 'lists') as item
            ),
            payload ->> 'additionalPlain'
        ) as description,
        payload ->> 'hostedUrl' as url,
        to_timestamp((payload ->> 'createdAt')::bigint / 1000.0) as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
