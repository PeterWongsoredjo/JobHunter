{% macro normalize_key(column) -%}
    nullif(regexp_replace(lower({{ column }}), '[^a-z0-9]+', '', 'g'), '')
{%- endmacro %}
