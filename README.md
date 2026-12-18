# saas-finance-analytics

## How to run

Requires Python 3.13 (Windows).

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/generate_billing.py
python scripts/load_raw.py
cd dbt ; dbt build   # runs models + tests
cd .. ; python scripts/export_marts.py   # Parquet for Power BI -> data/marts/
```

This writes four Stripe-like CSVs (plans, customers, subscriptions, invoices) to `data/raw/billing/` and prints a validation summary. The seed is fixed, so every run produces the same files. Raw data is git-ignored; regenerate it with the script.
