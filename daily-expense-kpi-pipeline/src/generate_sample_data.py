import csv
import random
from datetime import date, timedelta
from pathlib import Path

MERCHANTS = [
    ("FreshMart", "Groceries", (18.0, 95.0)),
    ("City Electric", "Utilities", (45.0, 130.0)),
    ("Metro Transit", "Transport", (3.5, 25.0)),
    ("Green Pharmacy", "Healthcare", (12.0, 65.0)),
    ("Bistro 24", "Dining", (14.0, 58.0)),
    ("StreamBox", "Subscriptions", (9.99, 19.99)),
    ("Cinema Hub", "Entertainment", (15.0, 42.0)),
    ("Urban Outfit", "Shopping", (22.0, 110.0)),
]
PAYMENT_METHODS = ["Credit Card", "Debit Card", "UPI", "Cash"]


def generate_sample_csv(output_dir: Path, days: int = 30, seed: int = 42) -> Path:
    random.seed(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_dir / "sample_expenses_30d.csv"

    start = date.today() - timedelta(days=days - 1)
    rows = []
    for offset in range(days):
        curr = start + timedelta(days=offset)
        for _ in range(random.randint(2, 5)):
            merchant, category, (lo, hi) = random.choice(MERCHANTS)
            amount = round(random.uniform(lo, hi), 2)
            rows.append({
                "expense_date": curr.isoformat(),
                "merchant": merchant,
                "category": category,
                "description": f"{category} purchase at {merchant}",
                "amount": amount,
                "payment_method": random.choice(PAYMENT_METHODS),
            })

    with out_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["expense_date", "merchant", "category", "description", "amount", "payment_method"],
        )
        writer.writeheader()
        writer.writerows(rows)

    return out_file
