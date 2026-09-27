{% macro decode_entities(expression) -%}
    replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(
        {{ expression }},
        '&amp;', '&'), '&#x26;', '&'), '&lt;', '<'), '&gt;', '>'), '&quot;', '"'), '&#39;', ''''),
        '&apos;', ''''), '&nbsp;', ' '), '&#xa0;', ' '), '&mdash;', '—'), '&ndash;', '–')
{%- endmacro %}


{% macro clean_html(column) -%}
    nullif(trim(regexp_replace(
        {{ decode_entities("regexp_replace(" ~ decode_entities(column) ~ ", '<[^>]*>', ' ', 'g')") }},
        '\s+', ' ', 'g')), '')
{%- endmacro %}
