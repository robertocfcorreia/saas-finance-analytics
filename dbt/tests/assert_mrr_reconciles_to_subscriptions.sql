-- fct_mrr covers non-duplicate customers only, so the recomputation does too
with months as (
    select cast(last_day(m) as date) as month_end
    from generate_series(date '2023-01-01', date '2025-12-01', interval 1 month) as t(m)
),

expected as (
    select m.month_end, coalesce(sum(p.monthly_price), 0) as expected_mrr
    from months as m
    left join {{ ref('stg_billing__subscriptions') }} as s
        on s.start_date <= m.month_end
        and (s.end_date is null or s.end_date >= m.month_end)
    left join {{ ref('stg_billing__customers') }} as c
        on s.customer_id = c.customer_id and not c.is_duplicate
    left join {{ ref('dim_plans') }} as p on s.plan_id = p.plan_id
    where c.customer_id is not null or s.customer_id is null
    group by m.month_end
),

actual as (
    select month_end, sum(mrr) as actual_mrr
    from {{ ref('fct_mrr') }}
    group by month_end
)

select e.month_end, e.expected_mrr, coalesce(a.actual_mrr, 0) as actual_mrr
from expected as e
left join actual as a using (month_end)
where e.expected_mrr != coalesce(a.actual_mrr, 0)
