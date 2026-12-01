import os
from fastapi import FastAPI, Header, HTTPException
from sqlalchemy import func, select

from src.config import RAW_DATA_DIR
from src.db import get_engine, get_session_factory, init_db
from src.etl import run_etl
from src.models import DailyKPI, Expense, ExpenseCategory

app = FastAPI(title="Daily Expense & KPI Pipeline API")


@app.get("/api/health")
def health():
    return {"status": "ok", "db_configured": bool(os.getenv("DATABASE_URL"))}


@app.get("/api/kpis")
def get_kpis(limit: int = 30):
    engine = get_engine()
    init_db(engine)
    SessionLocal = get_session_factory(engine)

    with SessionLocal() as session:
        kpis = (
            session.execute(select(DailyKPI).order_by(DailyKPI.kpi_date.desc()).limit(limit))
            .scalars()
            .all()
        )
        categories = session.execute(
            select(
                ExpenseCategory.name,
                ExpenseCategory.is_essential,
                ExpenseCategory.monthly_budget,
                func.coalesce(func.sum(Expense.amount), 0).label("total_spend"),
            )
            .outerjoin(Expense, Expense.category_id == ExpenseCategory.id)
            .group_by(ExpenseCategory.id)
            .order_by(func.coalesce(func.sum(Expense.amount), 0).desc())
        ).all()

    return {
        "daily_kpis": [
            {
                "date": k.kpi_date.isoformat(),
                "total_spend": float(k.total_spend),
                "tx_count": k.tx_count,
                "avg_tx_amount": float(k.avg_tx_amount),
                "essential_spend": float(k.essential_spend),
                "discretionary_spend": float(k.discretionary_spend),
                "rolling_7d_avg": float(k.rolling_7d_avg),
            }
            for k in kpis
        ],
        "categories": [
            {
                "name": c.name,
                "is_essential": c.is_essential,
                "monthly_budget": float(c.monthly_budget),
                "total_spend": float(c.total_spend),
            }
            for c in categories
        ],
    }


@app.get("/api/cron-etl")
@app.post("/api/run-etl")
def trigger_etl(authorization: str | None = Header(default=None)):
    cron_secret = os.getenv("CRON_SECRET")
    if cron_secret and authorization != f"Bearer {cron_secret}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    engine = get_engine()
    init_db(engine)
    SessionLocal = get_session_factory(engine)
    with SessionLocal() as session:
        stats = run_etl(session, RAW_DATA_DIR)
    return {"status": "success", "stats": stats}
