from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from src.models import DailyKPI, Expense, ExpenseCategory

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def sync_to_google_sheets(session: Session, credentials_path: str, sheet_id: str) -> dict[str, int]:
    if not sheet_id:
        raise ValueError("GOOGLE_SHEET_ID is not configured in .env")
    creds_file = Path(credentials_path)
    if not creds_file.exists():
        raise FileNotFoundError(f"Service account credentials not found: {creds_file}")

    creds = Credentials.from_service_account_file(str(creds_file), scopes=SCOPES)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(sheet_id)

    # 1. Sync Daily KPIs tab
    kpis = session.execute(select(DailyKPI).order_by(DailyKPI.kpi_date.desc())).scalars().all()
    kpi_rows = [
        [
            "Date",
            "Total Spend",
            "Tx Count",
            "Avg Ticket",
            "Essential Spend",
            "Discretionary Spend",
            "7-Day Rolling Avg",
        ]
    ]
    for k in kpis:
        kpi_rows.append([
            k.kpi_date.isoformat(),
            float(k.total_spend),
            k.tx_count,
            float(k.avg_tx_amount),
            float(k.essential_spend),
            float(k.discretionary_spend),
            float(k.rolling_7d_avg),
        ])

    _upsert_worksheet(spreadsheet, "Daily_KPIs", kpi_rows)

    # 2. Sync Category Summary tab
    cat_summary = session.execute(
        select(
            ExpenseCategory.name,
            ExpenseCategory.is_essential,
            ExpenseCategory.monthly_budget,
            func.sum(Expense.amount).label("total_spend"),
            func.count(Expense.id).label("tx_count"),
        )
        .join(Expense, Expense.category_id == ExpenseCategory.id)
        .group_by(ExpenseCategory.id)
        .order_by(func.sum(Expense.amount).desc())
    ).all()

    cat_rows = [["Category", "Essential", "Monthly Budget", "Total Spend", "Tx Count"]]
    for row in cat_summary:
        cat_rows.append([
            row.name,
            "Yes" if row.is_essential else "No",
            float(row.monthly_budget),
            float(row.total_spend),
            int(row.tx_count),
        ])

    _upsert_worksheet(spreadsheet, "Category_Summary", cat_rows)
    return {"daily_kpi_rows": len(kpi_rows) - 1, "category_rows": len(cat_rows) - 1}


def _upsert_worksheet(spreadsheet: gspread.Spreadsheet, title: str, rows: list[list]):
    try:
        ws = spreadsheet.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=title, rows=max(len(rows) + 10, 100), cols=10)
    ws.clear()
    ws.update(values=rows, range_name="A1")
    ws.format("A1:Z1", {"textFormat": {"bold": True}})
