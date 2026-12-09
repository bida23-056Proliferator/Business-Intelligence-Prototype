import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).parent
CLEAN = ROOT / "data" / "cleaned"
SNAPSHOT_DATE = pd.Timestamp("2026-11-30")


def load_data():
    """Load cleaned transaction and dimension tables."""
    loans = pd.read_csv(CLEAN / "loans.csv", parse_dates=["origination_date", "due_date"])
    payments = pd.read_csv(CLEAN / "payments.csv", parse_dates=["payment_date"])
    products = pd.read_csv(CLEAN / "products.csv")
    segments = pd.read_csv(CLEAN / "segments.csv")
    return loans, payments, products, segments


def create_date_dimension(loans):
    """Reusable calendar covering loan issue and due dates."""
    dates = pd.DataFrame({"date": pd.date_range(
        loans.origination_date.min(), max(SNAPSHOT_DATE, loans.due_date.max()), freq="D"
    )})
    dates["year"] = dates.date.dt.year
    dates["quarter"] = dates.date.dt.quarter
    dates["month"] = dates.date.dt.month
    dates["month_name"] = dates.date.dt.month_name()
    dates["year_month"] = dates.date.dt.to_period("M").astype(str)
    return dates


def build_model(as_of=SNAPSHOT_DATE):
    """Return one row per issued loan, the corresponding payments and calendar."""
    as_of = pd.Timestamp(as_of).normalize()
    if as_of > SNAPSHOT_DATE:
        raise ValueError("Reporting date cannot exceed the data snapshot")

    loans, payments, products, segments = load_data()
    dates = create_date_dimension(loans)
    loans = loans.loc[loans.origination_date <= as_of].copy()
    payments = payments.loc[(payments.payment_date <= as_of) & payments.loan_id.isin(loans.loan_id)].copy()

    # Aggregate payment events before joining to avoid duplicating loan amounts.
    totals = payments.groupby("loan_id").amount_bwp.sum()
    due_dates = payments.loan_id.map(loans.set_index("loan_id").due_date)
    timely = payments.loc[payments.payment_date <= due_dates].groupby("loan_id").amount_bwp.sum()

    model = loans.merge(products, on="product", validate="many_to_one")
    model = model.merge(segments, on="segment", validate="many_to_one")
    model = model.merge(dates, left_on="origination_date", right_on="date", validate="many_to_one")
    model = model.drop(columns="date")
    model["paid_bwp"] = model.loan_id.map(totals).fillna(0).round(2)
    model["paid_by_due_bwp"] = model.loan_id.map(timely).fillna(0).round(2)

    # Teaching assumption: cash is allocated to principal before charges.
    model["principal_outstanding_bwp"] = (model.principal_bwp - model.paid_bwp).clip(lower=0).round(2)
    model["remaining_due_bwp"] = (model.contractual_bwp - model.paid_bwp).clip(lower=0).round(2)
    model["settled"] = model.remaining_due_bwp.eq(0)
    model["matured"] = model.due_date <= as_of
    model["days_past_due"] = (as_of - model.due_date).dt.days.clip(lower=0)
    model.loc[model.settled, "days_past_due"] = 0
    model["overdue"] = model.days_past_due.gt(0) & ~model.settled
    model["settled_on_time"] = model.settled & model.paid_by_due_bwp.ge(model.contractual_bwp - 0.005)

    model["status"] = np.select(
        [model.settled_on_time, model.settled, model.overdue],
        ["Paid on time", "Paid late", "Overdue"],
        default="Current"
    )
    model["arrears_bucket"] = pd.cut(
        model.days_past_due, bins=[-1, 0, 7, 14, 30, np.inf],
        labels=["Not overdue", "1–7 days", "8–14 days", "15–30 days", "31+ days"]
    ).astype(str)

    # A loan must appear exactly once in the analytical model.
    assert len(model) == len(loans) and model.loan_id.is_unique
    assert abs(model.paid_bwp.sum() - payments.amount_bwp.sum()) < 0.01
    return model, payments, dates


def percentage(numerator, denominator):
    return float(numerator / denominator * 100) if denominator else None


def calculate_kpis(model):
    """Recompute metrics using the currently selected loan population."""
    matured = model.loc[model.matured]
    overdue = model.loc[model.overdue]
    outstanding = model.principal_outstanding_bwp.sum()
    par7_amount = model.loc[model.days_past_due > 7, "principal_outstanding_bwp"].sum()
    par30_amount = model.loc[model.days_past_due > 30, "principal_outstanding_bwp"].sum()

    return {
        "total_loans": len(model),
        "capital_disbursed_bwp": float(model.principal_bwp.sum()),
        "total_repayments_bwp": float(model.paid_bwp.sum()),
        "principal_outstanding_bwp": float(outstanding),
        "overdue_contractual_bwp": float(overdue.remaining_due_bwp.sum()),
        "overdue_loans": len(overdue),
        "on_time_rate": percentage(matured.settled_on_time.sum(), len(matured)),
        "collection_rate": percentage(matured.paid_bwp.sum(), matured.contractual_bwp.sum()),
        "par7_bwp": float(par7_amount),
        "par7": percentage(par7_amount, outstanding),
        "par30": percentage(par30_amount, outstanding),
        "median_decision_hours": float(model.decision_hours.median()) if len(model) else None,
        "high_risk_overdue": int((model.overdue & model.risk_band.eq("High")).sum())
    }


if __name__ == "__main__":
    portfolio, payments, dates = build_model()
    kpis = calculate_kpis(portfolio)

    OUT = ROOT / "data" / "modelled"
    OUT.mkdir(exist_ok=True)
    portfolio.to_csv(OUT / "loan_portfolio.csv", index=False, date_format="%Y-%m-%d")
    dates.to_csv(OUT / "date_dimension.csv", index=False, date_format="%Y-%m-%d")

    print("DATA MODEL CREATED SUCCESSFULLY")
    print(f"Loans: {len(portfolio):,}")
    print(f"Payment transactions: {len(payments):,}")
    print(f"Calendar dates: {len(dates):,}")
    print("\nKPI SUMMARY (synthetic data)")
    for name, value in kpis.items():
        display = f"{value:,.2f}" if isinstance(value, (float, int)) else "N/A"
        print(f"{name}: {display}")

    print("\nModelled files saved in data/modelled/")
