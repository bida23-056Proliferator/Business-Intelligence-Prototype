import numpy as np
import pandas as pd
from pathlib import Path

# 1. Project configuration
rng = np.random.default_rng(3009)

NUMBER_OF_LOANS = 50_000
START_DATE = pd.Timestamp("2024-01-01")
SNAPSHOT_DATE = pd.Timestamp("2026-11-30")

# Create data directory
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# Loan products and principal limits
products = {
    "Starter": (100, 500),
    "Boost": (501, 1200),
    "Advance": (1201, 3000),
    "Premium": (3001, 5000)
}

# Synthetic repayment probabilities by risk band
repayment_probabilities = {
    "Low":    [0.90, 0.07, 0.02, 0.01],
    "Medium": [0.82, 0.11, 0.05, 0.02],
    "High":   [0.60, 0.25, 0.10, 0.05]
}

# 2. Simulate business growth over time
day_offsets = np.arange(
    (SNAPSHOT_DATE - START_DATE).days + 1
)

weights = np.linspace(1, 2.5, len(day_offsets))

issue_offsets = rng.choice(
    day_offsets,
    size=NUMBER_OF_LOANS,
    p=weights / weights.sum()
)

loans = []
payments = []

# Function for recording repayment transactions
def record_payment(loan_id, date, amount):

    if date <= SNAPSHOT_DATE and round(amount, 2) > 0:

        payments.append({
            "payment_id": f"PAY-{len(payments) + 1:06d}",
            "loan_id": loan_id,
            "payment_date": date.date().isoformat(),
            "amount_bwp": round(amount, 2)
        })


# 3. Generate synthetic loan records
for i in range(NUMBER_OF_LOANS):

    loan_id = f"APL-{i + 1:06d}"

    product = rng.choice(
        list(products),
        p=[0.43, 0.31, 0.19, 0.07]
    )

    minimum, maximum = products[product]

    principal = int(
        rng.integers(minimum, maximum + 1)
    )

    segment = rng.choice(
        ["Student", "Employed"],
        p=[0.65, 0.35]
    )

    term = int(rng.choice([7, 14, 28]))

    risk = rng.choice(
        ["Low", "Medium", "High"],
        p=[0.55, 0.30, 0.15]
    )

    issue_date = START_DATE + pd.Timedelta(
        days=int(issue_offsets[i])
    )

    due_date = issue_date + pd.Timedelta(days=term)

    # Illustrative charges for synthetic data only
    charge = round(
        principal * (0.035 + 0.007 * term / 7), 2
    )

    contractual_amount = round(principal + charge, 2)

    decision_hours = round(
        float(rng.lognormal(1.65, 0.65)), 1
    )

    # Store the loan record
    loans.append({
        "loan_id": loan_id,
        "product": product,
        "segment": segment,
        "principal_bwp": principal,
        "charge_bwp": charge,
        "contractual_bwp": contractual_amount,
        "origination_date": issue_date.date().isoformat(),
        "due_date": due_date.date().isoformat(),
        "term_days": term,
        "risk_band": risk,
        "decision_hours": decision_hours
    })

    # Simulate repayment behaviour
    outcome = rng.choice(
        ["on_time", "late", "partial", "unpaid"],
        p=repayment_probabilities[risk]
    )

    if outcome == "on_time":

        # Simulate two instalments for some loans
        if rng.random() < 0.60:

            first_amount = round(
                contractual_amount * 0.40, 2
            )

            first_date = issue_date + pd.Timedelta(
                days=term // 2
            )

            record_payment(
                loan_id, first_date, first_amount
            )

            record_payment(
                loan_id,
                due_date,
                contractual_amount - first_amount
            )

        else:
            record_payment(
                loan_id, due_date, contractual_amount
            )

    elif outcome == "late":

        late_date = due_date + pd.Timedelta(
            days=int(rng.integers(1, 20))
        )

        record_payment(
            loan_id, late_date, contractual_amount
        )

    elif outcome == "partial":

        partial_date = issue_date + pd.Timedelta(
            days=term // 2
        )

        partial_amount = contractual_amount * rng.uniform(
            0.20, 0.80
        )

        record_payment(
            loan_id, partial_date, partial_amount
        )

    # Unpaid loans have no repayment transactions


# 4. Convert records into DataFrames
loans_df = pd.DataFrame(loans)
payments_df = pd.DataFrame(payments)

products_df = pd.DataFrame([
    {
        "product": name,
        "minimum_principal": limits[0],
        "maximum_principal": limits[1]
    }
    for name, limits in products.items()
])

segments_df = pd.DataFrame({
    "segment": ["Student", "Employed"]
})


# 5. Data integrity validation
assert loans_df.loan_id.is_unique

assert payments_df.payment_id.is_unique

assert payments_df.loan_id.isin(
    loans_df.loan_id
).all()

assert loans_df.principal_bwp.between(
    100, 5000
).all()

assert (
    pd.to_datetime(payments_df.payment_date)
    <= SNAPSHOT_DATE
).all()


# 6. Export the four related tables
loans_df.to_csv(
    DATA_DIR / "loans.csv", index=False
)

payments_df.to_csv(
    DATA_DIR / "payments.csv", index=False
)

products_df.to_csv(
    DATA_DIR / "products.csv", index=False
)

segments_df.to_csv(
    DATA_DIR / "segments.csv", index=False
)


# 7. Dataset generation summary
total_records = (
    len(loans_df)
    + len(payments_df)
    + len(products_df)
    + len(segments_df)
)

print("Dataset generation successful!")
print(f"Loans: {len(loans_df):,}")
print(f"Payment events: {len(payments_df):,}")
print(f"Total records: {total_records:,}")
print(f"Reporting snapshot: {SNAPSHOT_DATE.date()}")
print("Four CSV files created in the data folder.")