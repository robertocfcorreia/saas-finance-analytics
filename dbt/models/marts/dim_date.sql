with days as (
    select cast(unnest(generate_series(date '2023-01-01', date '2025-12-31', interval 1 day)) as date) as date
)

select
    date,
    year(date) as year,
    'Q' || quarter(date) as quarter,
    month(date) as month_num,
    strftime(date, '%b') as month_name,
    strftime(date, '%Y-%m') as year_month,
    cast(date_trunc('month', date) as date) as month_start,
    last_day(date) as month_end,
    date = last_day(date) as is_month_end
from days
