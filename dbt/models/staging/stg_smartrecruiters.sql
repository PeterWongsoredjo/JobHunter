with source as (
    select * from {{ source('raw', 'job_postings') }}
    where source = 'smartrecruiters'
),

renamed as (
    select
        source,
        board,
        source_job_id,
        payload ->> 'name' as title,
        payload -> 'company' ->> 'name' as company,
        payload -> 'location' ->> 'fullLocation' as location,
        upper(nullif(payload -> 'location' ->> 'country', '')) as country,
        coalesce((payload -> 'location' ->> 'remote')::boolean, false) as is_remote,
        payload -> 'experienceLevel' ->> 'id' as experience_level,
        {{ clean_html("concat_ws(' ',
            payload -> 'jobAd' -> 'sections' -> 'jobDescription' ->> 'text',
            payload -> 'jobAd' -> 'sections' -> 'qualifications' ->> 'text',
            payload -> 'jobAd' -> 'sections' -> 'additionalInformation' ->> 'text')") }} as description,
        payload ->> 'postingUrl' as url,
        (payload ->> 'releasedDate')::timestamptz as posted_at,
        extracted_date,
        extracted_at
    from source
)

select distinct on (source_job_id, extracted_date) *
from renamed
order by source_job_id, extracted_date, extracted_at desc
