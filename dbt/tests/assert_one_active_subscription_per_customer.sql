-- a customer should have at most one subscription live at each month_end
with months as (
    select cast(last_day(m) as date) as month_end
    from generate_series(date '2023-01-01', date '2025-12-01', interval 1 month) as t(m)
)

select s.customer_id, m.month_end, count(*) as n_active
from {{ ref('stg_billing__subscriptions') }} as s
inner join months as m
    on s.start_date <= m.month_end
    and (s.end_date is null or s.end_date >= m.month_end)
group by s.customer_id, m.month_end
having count(*) > 1
