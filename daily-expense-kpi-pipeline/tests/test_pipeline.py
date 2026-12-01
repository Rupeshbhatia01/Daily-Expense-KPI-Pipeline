from pathlib import Path
from decimal import Decimal
import pandas as pd
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from src.models import Base, DailyKPI, Expense
from src.etl import run_etl


def test_idempotent_etl_and_kpi_calculation(tmp_path: Path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    csv_file = raw_dir / "expenses.csv"
    pd.DataFrame([
        {
            "expense_date": "2026-11-30",
            "merchant": "FreshMart",
            "category": "Groceries",
            "description": "Weekly produce",
            "amount": 50.00,
            "payment_method": "Card",
        },
        {
            "expense_date": "2026-11-30",
            "merchant": "Bistro 24",
            "category": "Dining",
            "description": "Lunch",
            "amount": 30.00,
            "payment_method": "UPI",
        },
        {
            "expense_date": "2026-12-01",
            "merchant": "City Electric",
            "category": "Utilities",
            "description": "Power bill",
            "amount": 100.00,
            "payment_method": "Card",
        },
    ]).to_csv(csv_file, index=False)

    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        first_run = run_etl(session, raw_dir)
        assert first_run["extracted"] == 3
        assert first_run["loaded"] == 3
        assert first_run["kpi_days"] == 2

        # Re-running on same files must load 0 duplicates
        second_run = run_etl(session, raw_dir)
        assert second_run["loaded"] == 0

        total_expenses = session.execute(select(Expense)).scalars().all()
        assert len(total_expenses) == 3

        kpis = session.execute(select(DailyKPI).order_by(DailyKPI.kpi_date)).scalars().all()
        assert kpis[0].total_spend == Decimal("80.00")
        assert kpis[0].essential_spend == Decimal("50.00")
        assert kpis[0].discretionary_spend == Decimal("30.00")
        assert kpis[1].rolling_7d_avg == Decimal("90.00")
