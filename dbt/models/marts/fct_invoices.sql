select
    i.invoice_id,
    i.customer_id,
    i.subscription_id,
    s.plan_id,
    p.plan_name,
    p.billing_interval,
    i.invoice_date,
    cast(date_trunc('month', i.invoice_date) as date) as invoice_month,
    i.period_start,
    i.period_end,
    i.amount,
    i.currency,
    i.status,
    i.paid_at
from {{ ref('stg_billing__invoices') }} as i
left join {{ ref('stg_billing__subscriptions') }} as s using (subscription_id)
left join {{ ref('dim_plans') }} as p on s.plan_id = p.plan_id
