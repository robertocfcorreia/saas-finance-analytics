with first_subs as (
    select
        customer_id,
        min(start_date) as first_subscription_date
    from {{ ref('stg_billing__subscriptions') }}
    group by customer_id
)

select
    c.customer_id,
    c.company_name,
    c.country,
    c.created_at,
    f.first_subscription_date,
    c._loaded_at
from {{ ref('stg_billing__customers') }} as c
left join first_subs as f using (customer_id)
where not c.is_duplicate
