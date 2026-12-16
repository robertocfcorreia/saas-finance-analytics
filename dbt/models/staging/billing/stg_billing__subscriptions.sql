select
    subscription_id,
    customer_id,
    plan_id,
    cast(start_date as date) as start_date,
    cast(end_date as date) as end_date,
    status,
    _loaded_at
from {{ source('billing', 'subscriptions') }}
