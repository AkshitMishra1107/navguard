select distinct fund_house
from {{ ref('stg_amfi_nav') }}
where typed_valid = 1
