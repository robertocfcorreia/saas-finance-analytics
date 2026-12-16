with months as (
    select cast(last_day(m) as date) as month_end
    from generate_series(date '2023-01-01', date '2025-12-01', interval 1 month) as t(m)
),

customers as (
    select customer_id, created_at
    from {{ ref('dim_customers') }}
),

subs as (
    select s.customer_id, s.start_date, s.end_date, p.monthly_price
    from {{ ref('stg_billing__subscriptions') }} as s
    inner join {{ ref('dim_plans') }} as p using (plan_id)
),

-- every real customer x every month, so lag() always sees the previous month
customer_months as (
    select
        c.customer_id,
        c.created_at,
        m.month_end,
        coalesce(sum(s.monthly_price), 0) as mrr
    from customers as c
    cross join months as m
    left join subs as s
        on s.customer_id = c.customer_id
        and s.start_date <= m.month_end
        and (s.end_date is null or s.end_date >= m.month_end)
    group by c.customer_id, c.created_at, m.month_end
),

with_prev as (
    select
        *,
        coalesce(lag(mrr) over w, 0) as prev_mrr,
        coalesce(
            max(case when mrr > 0 then 1 else 0 end) over (
                partition by customer_id order by month_end
                rows between unbounded preceding and 1 preceding
            ), 0
        ) = 1 as had_mrr_before
    from customer_months
    window w as (partition by customer_id order by month_end)
)

select
    customer_id,
    month_end,
    mrr,
    prev_mrr,
    mrr - prev_mrr as mrr_change,
    case
        when month_end = date '2023-01-31' and mrr > 0
            and created_at < date '2023-01-01' then 'opening'
        when mrr > 0 and prev_mrr = 0 and not had_mrr_before then 'new'
        when mrr > 0 and prev_mrr = 0 then 'reactivation'
        when prev_mrr > 0 and mrr = 0 then 'churn'
        when mrr > prev_mrr then 'expansion'
        when mrr < prev_mrr then 'contraction'
        else 'retained'
    end as movement
from with_prev
where mrr > 0 or prev_mrr > 0
