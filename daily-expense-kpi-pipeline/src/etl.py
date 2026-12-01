import hashlib
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import DailyKPI, Expense, ExpenseCategory, PipelineRun

DEFAULT_BUDGETS = {
    "Groceries": (Decimal("600.00"), True),
    "Utilities": (Decimal("250.00"), True),
    "Transport": (Decimal("200.00"), True),
    "Healthcare": (Decimal("150.00"), True),
    "Dining": (Decimal("300.00"), False),
    "Entertainment": (Decimal("150.00"), False),
    "Shopping": (Decimal("250.00"), False),
    "Subscriptions": (Decimal("80.00"), False),
}


def compute_tx_hash(expense_date: str, merchant: str, amount: str, description: str) -> str:
    payload = f"{expense_date}|{merchant.strip().lower()}|{amount}|{description.strip().lower()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_csv_files(raw_dir: Path) -> pd.DataFrame:
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        return pd.DataFrame()

    frames = []
    for path in csv_files:
        df = pd.read_csv(path)
        df["source_file"] = path.name
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def transform_expenses(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    cleaned = df.copy()
    cleaned["expense_date"] = pd.to_datetime(cleaned["expense_date"], errors="coerce").dt.date
    cleaned["amount"] = pd.to_numeric(cleaned["amount"], errors="coerce")
    cleaned = cleaned.dropna(subset=["expense_date", "amount", "merchant", "category"])
    cleaned = cleaned[cleaned["amount"] > 0].copy()

    cleaned["merchant"] = cleaned["merchant"].astype(str).str.strip().str.title()
    cleaned["category"] = cleaned["category"].astype(str).str.strip().str.title()
    cleaned["description"] = cleaned.get("description", pd.Series("", index=cleaned.index)).fillna("").astype(str).str.strip()
    cleaned["payment_method"] = cleaned.get("payment_method", pd.Series("Card", index=cleaned.index)).fillna("Card").astype(str).str.strip()

    cleaned["amount_dec"] = cleaned["amount"].apply(
        lambda x: Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    )
    cleaned["tx_hash"] = cleaned.apply(
        lambda r: compute_tx_hash(
            r["expense_date"].isoformat(),
            r["merchant"],
            str(r["amount_dec"]),
            r["description"],
        ),
        axis=1,
    )
    return cleaned.drop_duplicates(subset=["tx_hash"])


def ensure_categories(session: Session, category_names: set[str]) -> dict[str, int]:
    existing = {
        c.name: c.id
        for c in session.execute(select(ExpenseCategory)).scalars().all()
    }
    for name in sorted(category_names):
        if name not in existing:
            budget, essential = DEFAULT_BUDGETS.get(name, (Decimal("200.00"), False))
            cat = ExpenseCategory(name=name, monthly_budget=budget, is_essential=essential)
            session.add(cat)
            session.flush()
            existing[name] = cat.id
    return existing


def load_expenses(session: Session, df: pd.DataFrame) -> int:
    if df.empty:
        return 0

    cat_map = ensure_categories(session, set(df["category"].unique()))
    existing_hashes = set(session.execute(select(Expense.tx_hash)).scalars().all())

    loaded_count = 0
    for row in df.itertuples(index=False):
        if row.tx_hash in existing_hashes:
            continue
        expense = Expense(
            tx_hash=row.tx_hash,
            expense_date=row.expense_date,
            merchant=row.merchant,
            description=row.description or None,
            amount=row.amount_dec,
            payment_method=row.payment_method,
            category_id=cat_map[row.category],
            source_file=row.source_file,
        )
        session.add(expense)
        existing_hashes.add(row.tx_hash)
        loaded_count += 1

    session.flush()
    return loaded_count


def refresh_daily_kpis(session: Session) -> int:
    rows = session.execute(
        select(
            Expense.expense_date,
            Expense.amount,
            ExpenseCategory.is_essential,
        ).join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
    ).all()

    if not rows:
        return 0

    df = pd.DataFrame(rows, columns=["kpi_date", "amount", "is_essential"])
    df["amount"] = df["amount"].astype(float)
    df["essential_amt"] = df.apply(lambda r: r["amount"] if r["is_essential"] else 0.0, axis=1)
    df["discretionary_amt"] = df.apply(lambda r: 0.0 if r["is_essential"] else r["amount"], axis=1)

    daily = (
        df.groupby("kpi_date", as_index=False)
        .agg(
            total_spend=("amount", "sum"),
            tx_count=("amount", "count"),
            avg_tx_amount=("amount", "mean"),
            essential_spend=("essential_amt", "sum"),
            discretionary_spend=("discretionary_amt", "sum"),
        )
        .sort_values("kpi_date")
    )
    daily["rolling_7d_avg"] = daily["total_spend"].rolling(window=7, min_periods=1).mean()

    now = datetime.now(timezone.utc)
    for r in daily.itertuples(index=False):
        kpi = session.get(DailyKPI, r.kpi_date)
        vals = {
            "total_spend": Decimal(str(round(r.total_spend, 2))),
            "tx_count": int(r.tx_count),
            "avg_tx_amount": Decimal(str(round(r.avg_tx_amount, 2))),
            "essential_spend": Decimal(str(round(r.essential_spend, 2))),
            "discretionary_spend": Decimal(str(round(r.discretionary_spend, 2))),
            "rolling_7d_avg": Decimal(str(round(r.rolling_7d_avg, 2))),
            "updated_at": now,
        }
        if kpi is None:
            session.add(DailyKPI(kpi_date=r.kpi_date, **vals))
        else:
            for k, v in vals.items():
                setattr(kpi, k, v)

    session.flush()
    return len(daily)


def run_etl(session: Session, raw_dir: Path) -> dict[str, int]:
    raw_df = extract_csv_files(raw_dir)
    extracted = len(raw_df)
    clean_df = transform_expenses(raw_df)
    loaded = load_expenses(session, clean_df)
    kpi_days = refresh_daily_kpis(session)

    session.add(
        PipelineRun(
            records_extracted=extracted,
            records_loaded=loaded,
            status="SUCCESS",
            notes=f"Refreshed {kpi_days} daily KPI rows.",
        )
    )
    session.commit()
    return {"extracted": extracted, "loaded": loaded, "kpi_days": kpi_days}
