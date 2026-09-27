select
    ats as source,
    slug as board,
    name as company,
    upper(country) as country,
    known_sponsor
from {{ source('raw', 'companies') }}
