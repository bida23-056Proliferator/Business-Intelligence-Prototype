import pandas as pd
from pathlib import Path

ROOT = Path(__file__).parent
RAW = ROOT / "data"
CLEAN = RAW / "cleaned"
DOCS = ROOT / "docs"

SNAPSHOT = pd.Timestamp("2026-11-30")

CLEAN.mkdir(exist_ok=True)
DOCS.mkdir(exist_ok=True)


# 1. Clean and inspect each dataset
def clean_table(name):

    df = pd.read_csv(RAW / f"{name}.csv")

    raw_rows = len(df)

    # Remove unnecessary spaces
    for col in df.select_dtypes(
        include=["object", "string"]
    ).columns:

        df[col] = (
            df[col]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    # Remove duplicate records
    df = df.drop_duplicates().copy()

    # Check missing values
    missing = int(df.isna().sum().sum())

    if missing:
        raise ValueError(
            f"{name}: {missing} missing values require review"
        )

    return df, {
        "table": name,
        "raw_rows": raw_rows,
        "cleaned_rows": len(df),
        "duplicates_removed": raw_rows - len(df),
        "missing_values": missing
    }


# 2. Load and clean all four tables
loans, r1 = clean_table("loans")
payments, r2 = clean_table("payments")
products, r3 = clean_table("products")
segments, r4 = clean_table("segments")


# 3. Standardise date formats
for col in ["origination_date", "due_date"]:

    loans[col] = pd.to_datetime(
        loans[col], errors="raise"
    )

payments["payment_date"] = pd.to_datetime(
    payments["payment_date"], errors="raise"
)


# 4. Standardise numerical data types
for col in [
    "principal_bwp",
    "charge_bwp",
    "contractual_bwp",
    "term_days",
    "decision_hours"
]:

    loans[col] = pd.to_numeric(
        loans[col], errors="raise"
    )

payments["amount_bwp"] = pd.to_numeric(
    payments["amount_bwp"], errors="raise"
)

for col in ["minimum_principal", "maximum_principal"]:

    products[col] = pd.to_numeric(
        products[col], errors="raise"
    )


# 5. Data integrity checks
def check(condition, message):

    if not bool(condition):
        raise ValueError(message)


check(loans.loan_id.is_unique, "Conflicting loan IDs")
check(payments.payment_id.is_unique, "Conflicting payment IDs")

check(products["product"].is_unique, "Duplicate product keys")
check(segments["segment"].is_unique, "Duplicate segment keys")

check(
    payments.loan_id.isin(loans.loan_id).all(),
    "Orphaned payments"
)

check(
    loans["product"].isin(products["product"]).all(),
    "Unknown product"
)

check(
    loans["segment"].isin(segments["segment"]).all(),
    "Unknown customer segment"
)

check(
    loans.risk_band.isin(["Low", "Medium", "High"]).all(),
    "Invalid risk category"
)

check(
    loans.term_days.isin([7, 14, 28]).all(),
    "Invalid loan duration"
)

check(
    loans.principal_bwp.between(100, 5000).all(),
    "Invalid principal amount"
)

check(
    (loans.charge_bwp >= 0).all(),
    "Negative charge"
)

check(
    (loans.decision_hours >= 0).all(),
    "Invalid decision time"
)

check(
    (payments.amount_bwp > 0).all(),
    "Invalid repayment amount"
)

# Validate principal against its product limits
limits = loans.merge(
    products,
    on="product",
    validate="many_to_one"
)

check(
    limits.principal_bwp.between(
        limits.minimum_principal,
        limits.maximum_principal
    ).all(),
    "Principal outside product limits"
)

# Verify contractual amount
check(
    (
        loans.contractual_bwp
        - loans.principal_bwp
        - loans.charge_bwp
    ).abs().le(0.01).all(),
    "Contractual amount does not reconcile"
)

# Validate dates
check(
    (
        (loans.due_date - loans.origination_date).dt.days
        == loans.term_days
    ).all(),
    "Incorrect due date"
)

check(
    (loans.origination_date <= SNAPSHOT).all(),
    "Future loan detected"
)

check(
    (payments.payment_date <= SNAPSHOT).all(),
    "Future payment detected"
)

issue_dates = payments.loan_id.map(
    loans.set_index("loan_id").origination_date
)

check(
    (payments.payment_date >= issue_dates).all(),
    "Payment predates loan"
)

# Check for overpayments
paid = payments.groupby("loan_id").amount_bwp.sum()

contractual = loans.set_index("loan_id").contractual_bwp

check(
    (paid <= contractual.reindex(paid.index) + 0.01).all(),
    "Overpayment detected"
)


# 6. Export cleaned datasets
tables = {
    "loans": loans,
    "payments": payments,
    "products": products,
    "segments": segments
}

for name, df in tables.items():

    df.to_csv(
        CLEAN / f"{name}.csv",
        index=False,
        date_format="%Y-%m-%d"
    )


# 7. Generate a data quality report
report = pd.DataFrame([r1, r2, r3, r4])
report["validation"] = "Passed"

report.to_csv(
    DOCS / "data_quality_report.csv",
    index=False
)

print("DATA QUALITY REPORT")
print(report.to_string(index=False))

print("\nAll data integrity checks passed.")
print("Cleaned files saved in data/cleaned/")
print("Quality report saved in docs/data_quality_report.csv")