select
    plan_id,
    plan_name,
    billing_interval,
    cast(price as decimal(12, 2)) as price,
    currency,
    _loaded_at
from {{ source('billing', 'plans') }}
