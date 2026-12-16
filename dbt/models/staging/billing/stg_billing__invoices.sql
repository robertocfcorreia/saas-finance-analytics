select
    invoice_id,
    customer_id,
    subscription_id,
    cast(invoice_date as date) as invoice_date,
    cast(period_start as date) as period_start,
    cast(period_end as date) as period_end,
    cast(amount as decimal(12, 2)) as amount,
    currency,
    status,
    cast(paid_at as date) as paid_at,
    _loaded_at
from {{ source('billing', 'invoices') }}
qualify row_number() over (partition by invoice_id order by _loaded_at) = 1
