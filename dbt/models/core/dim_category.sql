select distinct category_raw, scheme_type, category_group, category
from {{ ref('stg_amfi_nav') }}
where typed_valid = 1
