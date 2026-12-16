select
    plan_id,
    plan_name,
    billing_interval,
    price,
    currency,
    cast(
        case billing_interval
            when 'monthly' then price
            when 'annual' then price / 12
        end as decimal(12, 2)
    ) as monthly_price,
    _loaded_at
from {{ ref('stg_billing__plans') }}
