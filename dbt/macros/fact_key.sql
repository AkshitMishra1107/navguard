{% macro fact_key(columns) %}
    {% set expression %}
        concat({% for column in columns %}cast({{ column }} as varchar){% if not loop.last %}, '|', {% endif %}{% endfor %})
    {% endset %}
    {% if target.type == 'athena' %}
        lower(to_hex(md5(to_utf8({{ expression }}))))
    {% else %}
        md5({{ expression }})
    {% endif %}
{% endmacro %}
