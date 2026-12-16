select
    customer_id,
    company_name,
    country,
    cast(created_at as date) as created_at,
    row_number() over (
        partition by company_name
        order by created_at, customer_id
    ) > 1 as is_duplicate,
    _loaded_at
from {{ source('billing', 'customers') }}
