select customer_id, month_end, count(*) as n_rows
from {{ ref('fct_mrr') }}
group by customer_id, month_end
having count(*) > 1
