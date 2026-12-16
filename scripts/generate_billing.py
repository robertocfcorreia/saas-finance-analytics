"""
Generate raw, Stripe-like billing data for "Fluxo", a fictional B2B SaaS.

Output (data/raw/billing/):
    plans.csv, customers.csv, subscriptions.csv, invoices.csv

Period: 2023-01-01 to 2025-12-31. Fixed seed (42), so every run gives the
same files. No external data or APIs are used.

Modelling notes
---------------
- ~150 customers already exist on 2023-01-01 (created in 2021-2022); new
  customers arrive every month at a growing rate.
- Every subscription starts on the 1st of a month.
- Churn, upgrades and downgrades are decided only when a billing period ends
  (no proration). Monthly rates are compounded for annual plans, so an annual
  plan gets one bigger "decision" per year instead of twelve small ones.
- A plan change closes the old subscription (status upgraded/downgraded,
  end_date = last day of its period) and opens a new one the next day with
  the same billing interval.
- end_date is the last day of service (inclusive). Empty = still active.
- The data is a snapshot taken on 2025-12-31: a payment that would land after
  that date is shown as "open" with an empty paid_at.

DELIBERATE DATA ISSUES (to be found and fixed in later cleaning steps)
---------------------------------------------------------------------
1. Duplicate invoice rows: ~1% of invoice rows appear twice, exactly
   identical (same invoice_id and every other column).
2. Duplicate customers: 5 customers appear a second time with the same
   company_name, a new customer_id, a later created_at, and no
   subscriptions or invoices.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
SEED = 42
START = date(2023, 1, 1)
END = date(2025, 12, 31)
CURRENCY = "EUR"

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "billing"

N_INITIAL_CUSTOMERS = 150
# Expected new customers in month m (m = 1..35): NEW_BASE * (1 + NEW_GROWTH)^m
NEW_BASE = 6.0
NEW_GROWTH = 0.03

MONTHLY_CHURN = 0.015
MONTHLY_UPGRADE = 0.010
MONTHLY_DOWNGRADE = 0.003

TIERS = ["starter", "growth", "enterprise"]  # ordered low -> high
TIER_WEIGHTS = [0.50, 0.35, 0.15]
ANNUAL_SHARE = 0.30

# tier -> (monthly price, annual price)
PRICES = {
    "starter": (300, 3060),
    "growth": (900, 9180),
    "enterprise": (3000, 30600),
}

COUNTRIES = ["PT", "ES", "FR", "DE", "GB", "NL"]
COUNTRY_WEIGHTS = [0.30, 0.20, 0.15, 0.15, 0.10, 0.10]
LEGAL_SUFFIX = {
    "PT": "Lda",
    "ES": "S.L.",
    "FR": "SAS",
    "DE": "GmbH",
    "GB": "Ltd",
    "NL": "B.V.",
}

NAME_PREFIXES = [
    "Nova", "Atlas", "Lumen", "Vertex", "Orbit", "Pixel", "Cobalt", "Delta",
    "Harbor", "Summit", "Bright", "Clear", "Swift", "Prime", "Blue", "Green",
    "Iron", "Silver", "North", "Polar", "Terra", "Aqua", "Solar", "Echo",
    "Pulse", "Quantum", "Rapid", "Smart", "True", "Urban",
]
NAME_NOUNS = [
    "Logistics", "Labs", "Systems", "Foods", "Retail", "Health", "Energy",
    "Media", "Analytics", "Freight", "Studio", "Consulting", "Robotics",
    "Textiles", "Travel", "Finance", "Pharma", "Software", "Design",
    "Mobility", "Farms", "Works", "Networks", "Capital", "Ventures",
    "Supply", "Motors", "Clinics", "Education", "Security",
]

INVOICE_STATUSES = ["paid", "open", "void"]
INVOICE_STATUS_WEIGHTS = [0.96, 0.03, 0.01]
MAX_PAYMENT_DELAY_DAYS = 30

DUPLICATE_INVOICE_SHARE = 0.01
N_DUPLICATE_CUSTOMERS = 5

rng = np.random.default_rng(SEED)


# --------------------------------------------------------------------------
# Date helpers
# --------------------------------------------------------------------------
def add_months(d: date, n: int) -> date:
    """Move a 1st-of-month date forward by n months."""
    total = d.year * 12 + (d.month - 1) + n
    return date(total // 12, total % 12 + 1, 1)


def months_in(interval: str) -> int:
    return 1 if interval == "monthly" else 12


def period_end(period_start: date, interval: str) -> date:
    return add_months(period_start, months_in(interval)) - timedelta(days=1)


def random_date(lo: date, hi: date) -> date:
    """Uniform random date in [lo, hi]."""
    return lo + timedelta(days=int(rng.integers(0, (hi - lo).days + 1)))


def plan_id(tier: str, interval: str) -> str:
    return f"{tier}_{interval}"


# --------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------
def build_plans() -> pd.DataFrame:
    rows = []
    for tier in TIERS:
        monthly, annual = PRICES[tier]
        for interval, price in (("monthly", monthly), ("annual", annual)):
            rows.append({
                "plan_id": plan_id(tier, interval),
                "plan_name": tier.capitalize(),
                "billing_interval": interval,
                "price": float(price),
                "currency": CURRENCY,
            })
    return pd.DataFrame(rows)


class NameFactory:
    """Unique company names like 'Nova Logistics Lda'."""

    def __init__(self) -> None:
        self.used: set[str] = set()

    def make(self, country: str) -> str:
        while True:
            base = f"{rng.choice(NAME_PREFIXES)} {rng.choice(NAME_NOUNS)}"
            name = f"{base} {LEGAL_SUFFIX[country]}"
            if name not in self.used:
                self.used.add(name)
                return name


def simulate() -> tuple[list[dict], list[dict]]:
    """Run the month-by-month simulation. Returns (customers, subscriptions)."""
    names = NameFactory()
    customers: list[dict] = []
    subscriptions: list[dict] = []
    # Open subscriptions: index into `subscriptions` -> current period start
    open_subs: dict[int, date] = {}

    def new_subscription(customer_id: str, tier: str, interval: str, start: date) -> None:
        subscriptions.append({
            "subscription_id": f"sub_{len(subscriptions) + 1:05d}",
            "customer_id": customer_id,
            "tier": tier,
            "interval": interval,
            "start_date": start,
            "end_date": None,
            "status": "active",
        })
        open_subs[len(subscriptions) - 1] = start

    def new_customer(created_at: date, sub_start: date) -> None:
        country = str(rng.choice(COUNTRIES, p=COUNTRY_WEIGHTS))
        customer_id = f"cus_{len(customers) + 1:05d}"
        customers.append({
            "customer_id": customer_id,
            "company_name": names.make(country),
            "country": country,
            "created_at": created_at,
        })
        tier = str(rng.choice(TIERS, p=TIER_WEIGHTS))
        interval = "annual" if rng.random() < ANNUAL_SHARE else "monthly"
        new_subscription(customer_id, tier, interval, sub_start)

    month_starts = [add_months(START, i) for i in range(36)]

    for m, month in enumerate(month_starts):
        if m == 0:
            for _ in range(N_INITIAL_CUSTOMERS):
                new_customer(random_date(date(2021, 1, 1), date(2022, 12, 31)), month)
            continue

        # 1) Renewal decisions for subscriptions whose next period starts now.
        for idx in list(open_subs):
            sub = subscriptions[idx]
            k = months_in(sub["interval"])
            if add_months(open_subs[idx], k) != month:
                continue  # mid-period: nothing can change

            tier_pos = TIERS.index(sub["tier"])
            p_churn = 1 - (1 - MONTHLY_CHURN) ** k
            p_up = 1 - (1 - MONTHLY_UPGRADE) ** k if tier_pos < len(TIERS) - 1 else 0.0
            p_down = 1 - (1 - MONTHLY_DOWNGRADE) ** k if tier_pos > 0 else 0.0

            u = rng.random()
            if u < p_churn:
                outcome = "canceled"
            elif u < p_churn + p_up:
                outcome = "upgraded"
            elif u < p_churn + p_up + p_down:
                outcome = "downgraded"
            else:
                open_subs[idx] = month  # renews on the same plan
                continue

            sub["end_date"] = month - timedelta(days=1)
            sub["status"] = outcome
            del open_subs[idx]
            if outcome != "canceled":
                new_tier = TIERS[tier_pos + (1 if outcome == "upgraded" else -1)]
                new_subscription(sub["customer_id"], new_tier, sub["interval"], month)

        # 2) New customers sign up during the previous month, start on the 1st.
        n_new = rng.poisson(NEW_BASE * (1 + NEW_GROWTH) ** m)
        prev_month = add_months(month, -1)
        for _ in range(n_new):
            new_customer(random_date(prev_month, month - timedelta(days=1)), month)

    return customers, subscriptions


def add_duplicate_customers(customers: list[dict]) -> list[dict]:
    """Issue #2: re-add a few customers under a new ID, created later."""
    picks = rng.choice(len(customers), size=N_DUPLICATE_CUSTOMERS, replace=False)
    dupes = []
    for i, pick in enumerate(sorted(picks)):
        original = customers[pick]
        created = original["created_at"] + timedelta(days=int(rng.integers(30, 366)))
        dupes.append({
            "customer_id": f"cus_{len(customers) + i + 1:05d}",
            "company_name": original["company_name"],
            "country": original["country"],
            "created_at": min(created, END),
        })
    return customers + dupes


def build_invoices(subscriptions: list[dict]) -> pd.DataFrame:
    rows = []
    for sub in subscriptions:
        interval = sub["interval"]
        price = PRICES[sub["tier"]][0 if interval == "monthly" else 1]
        last_day = sub["end_date"] or END
        p_start = sub["start_date"]
        while p_start <= last_day:
            status = str(rng.choice(INVOICE_STATUSES, p=INVOICE_STATUS_WEIGHTS))
            paid_at = None
            if status == "paid":
                paid_at = p_start + timedelta(days=int(rng.integers(0, MAX_PAYMENT_DELAY_DAYS + 1)))
                if paid_at > END:  # not yet paid at snapshot date
                    status, paid_at = "open", None
            rows.append({
                "customer_id": sub["customer_id"],
                "subscription_id": sub["subscription_id"],
                "invoice_date": p_start,
                "period_start": p_start,
                "period_end": period_end(p_start, interval),
                "amount": float(price),
                "currency": CURRENCY,
                "status": status,
                "paid_at": paid_at,
            })
            p_start = add_months(p_start, months_in(interval))

    df = pd.DataFrame(rows).sort_values(["invoice_date", "subscription_id"], kind="stable")
    df.insert(0, "invoice_id", [f"in_{i:06d}" for i in range(1, len(df) + 1)])

    # Issue #1: duplicate ~1% of rows exactly, placed next to the original.
    n_dupes = round(len(df) * DUPLICATE_INVOICE_SHARE)
    dupes = df.sample(n=n_dupes, random_state=SEED)
    df = pd.concat([df, dupes]).sort_values(["invoice_date", "invoice_id"], kind="stable")
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
def print_summary() -> None:
    """Read the CSVs back from disk and print sanity checks."""
    plans = pd.read_csv(OUT_DIR / "plans.csv")
    customers = pd.read_csv(OUT_DIR / "customers.csv")
    subs = pd.read_csv(OUT_DIR / "subscriptions.csv", parse_dates=["start_date", "end_date"])
    invoices = pd.read_csv(OUT_DIR / "invoices.csv")

    print("\n=== Row counts ===")
    for name, df in [("plans", plans), ("customers", customers),
                     ("subscriptions", subs), ("invoices", invoices)]:
        print(f"  {name + '.csv':<20}{len(df):>8,}")
    print(f"  (invoices incl. {invoices.duplicated().sum()} exact duplicate rows; "
          f"customers incl. {customers['company_name'].duplicated().sum()} duplicate names)")

    plans["mrr"] = np.where(plans["billing_interval"] == "monthly",
                            plans["price"], plans["price"] / 12)
    subs = subs.merge(plans[["plan_id", "mrr"]], on="plan_id", how="left")

    print("\n=== Active customers and MRR at year end ===")
    print("  (active on that date: start_date <= date and end_date empty or >= date)")
    mrr = 0.0
    for year in (2023, 2024, 2025):
        d = pd.Timestamp(year, 12, 31)
        active = subs[(subs["start_date"] <= d) & (subs["end_date"].isna() | (subs["end_date"] >= d))]
        mrr = active["mrr"].sum()
        print(f"  {d.date()}  customers: {active['customer_id'].nunique():>4}   "
              f"MRR: EUR {mrr:>12,.2f}")

    print(f"\n=== Ending ARR (MRR x 12) ===\n  EUR {mrr * 12:,.2f}")

    clean = invoices.drop_duplicates()
    mix = clean["status"].value_counts(normalize=True).mul(100).round(1)
    print("\n=== Extra checks ===")
    print("  invoice status %: " + ", ".join(f"{k} {v}" for k, v in mix.items()))
    print("  subscription status: " + ", ".join(
        f"{k} {v}" for k, v in subs["status"].value_counts().items()))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    plans = build_plans()
    customers, subscriptions = simulate()
    customers = add_duplicate_customers(customers)
    invoices = build_invoices(subscriptions)

    customers_df = pd.DataFrame(customers)
    subs_df = pd.DataFrame(subscriptions)
    subs_df.insert(2, "plan_id", [plan_id(t, i) for t, i in zip(subs_df["tier"], subs_df["interval"])])
    subs_df = subs_df.drop(columns=["tier", "interval"])

    csv_opts = {"index": False, "lineterminator": "\n", "float_format": "%.2f"}
    plans.to_csv(OUT_DIR / "plans.csv", **csv_opts)
    customers_df.to_csv(OUT_DIR / "customers.csv", **csv_opts)
    subs_df.to_csv(OUT_DIR / "subscriptions.csv", **csv_opts)
    invoices.to_csv(OUT_DIR / "invoices.csv", **csv_opts)

    print(f"Wrote 4 CSVs to {OUT_DIR}")
    print_summary()


if __name__ == "__main__":
    main()
