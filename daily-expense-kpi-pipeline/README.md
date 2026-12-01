# Daily Expense & KPI Pipeline

An end-to-end data analytics pipeline built with **Python (SQLAlchemy 2.0)**, **PostgreSQL**, **Power BI**, and the **Google Sheets API**.

## Architecture

1. **Extract & Transform (`src/etl.py`)**: Reads daily expense CSVs from `data/raw/`, normalizes dates/merchants/categories, and computes deterministic SHA-256 `tx_hash` keys for idempotent loading.
2. **Load & Aggregate (`src/models.py`, `src/db.py`)**: Persists normalized transactions to PostgreSQL (`expenses`, `expense_categories`) and computes `daily_kpis` (total spend, transaction count, average ticket, essential vs. discretionary split, and 7-day rolling average) plus `pipeline_runs` audit logs.
3. **BI & Reporting (`sql/kpi_views.sql`, `src/sheets_sync.py`)**:
   - **Power BI**: Connect Power BI Desktop directly to PostgreSQL (`vw_daily_expense_summary`, `vw_category_monthly_kpi`).
   - **Google Sheets**: Push `Daily_KPIs` and `Category_Summary` tabs via a Google Cloud Service Account (`gspread`).

## Quick Start

1. **Install dependencies**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Start PostgreSQL (optional Docker)** & configure `.env`:
   ```bash
   cp .env.example .env
   docker compose up -d
   ```

3. **Run the pipeline** (initialize tables, generate 30-day sample CSV, and run ETL):
   ```bash
   python run_pipeline.py --all
   ```

4. **Apply Power BI analytical views** (if not using Docker's auto-init):
   ```bash
   psql "$DATABASE_URL" -f sql/kpi_views.sql
   ```

5. **Sync to Google Sheets** (after placing your Service Account `credentials.json` and setting `GOOGLE_SHEET_ID` in `.env`):
   ```bash
   python run_pipeline.py --sync-sheets
   ```

6. **Run tests**:
   ```bash
   pytest -v
   ```

## Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit: Daily Expense & KPI Pipeline"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

## Deploy to Vercel

1. Create a cloud PostgreSQL database (e.g., Neon, Supabase, or Vercel Postgres) and copy its connection string.
2. In **Vercel Dashboard → Add New Project**, import your GitHub repository.
3. Add **Environment Variables** in Vercel:
   - `DATABASE_URL` = `postgresql+psycopg2://<user>:<password>@<host>:5432/<dbname>?sslmode=require`
   - `CRON_SECRET` = any random secret string (protects `/api/cron-etl`)
4. Click **Deploy**. Your dashboard will be live at `/` and API endpoints at `/api/kpis` and `/api/health`.
