select *
from {{ ref('fct_jobs') }}
where is_active
    and role_category in ('data_engineering', 'ai_ml', 'software_engineering')
    and seniority in ('intern', 'entry')
    and (
        location_group in ('indonesia', 'remote')
        or sponsorship = 'yes'
        or (known_sponsor and sponsorship <> 'no')
    )
