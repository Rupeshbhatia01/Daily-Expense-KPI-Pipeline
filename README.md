# Daily Expense & KPI Pipeline

An end-to-end data analytics pipeline and interactive dashboard built with **Python (SQLAlchemy 2.0)**, **PostgreSQL**, **Power BI**, **Google Sheets API**, and **Vercel**.

It works in two modes:
1. **Zero-DB Browser Mode (Vercel-ready)**: Runs directly in the browser using `localStorage` so you can add expenses, import CSVs, or load 30-day sample data with no external database required.
2. **Full ETL & BI Pipeline Mode**: Runs an idempotent Python ETL pipeline that loads CSV transactions into PostgreSQL, computes daily KPIs and 7-day rolling averages, exposes Power BI analytical views, and syncs summaries to Google Sheets.

---

## Features

- **Idempotent ETL (`src/etl.py`)**: Normalizes dates, merchants, categories, and amounts, and generates deterministic SHA-256 `tx_hash` keys so re-running the pipeline never inserts duplicate transactions.
- **KPI Aggregation (`src/models.py`)**: Tracks daily total spend, transaction count, average ticket size, essential vs. discretionary spend, and a 7-day rolling average in `daily_kpis`.
- **Power BI Analytical Views (`sql/kpi_views.sql`)**: Ready-to-query SQL views (`vw_daily_expense_summary` and `vw_category_monthly_kpi`) with budget utilization and variance status (`On Track`, `Near Limit`, `Over Budget`).
- **Google Sheets Sync (`src/sheets_sync.py`)**: Pushes `Daily_KPIs` and `Category_Summary` tabs to Google Sheets using a Google Cloud Service Account.
- **Interactive Web Dashboard (`public/index.html`)**: Instant client-side KPI calculation with `localStorage` persistence, CSV import, manual expense entry, and 30-day sample data generation.

---

## Project Structure

```text
Daily-Expense-KPI-Pipeline/
├── api/
│   └── index.py                 # FastAPI serverless endpoints (/api/health, /api/kpis, /api/run-etl)
├── data/
│   └── raw/                     # Drop daily expense CSV files here
├── public/
│   └── index.html               # Interactive KPI dashboard (browser localStorage)
├── sql/
│   └── kpi_views.sql            # PostgreSQL views for Power BI
├── src/
│   ├── config.py                # Environment & database configuration
│   ├── db.py                    # SQLAlchemy engine & session factory
│   ├── etl.py                   # Extract, transform, deduplicate, and KPI aggregation
│   ├── generate_sample_data.py  # 30-day sample CSV generator
│   ├── models.py                # SQLAlchemy ORM models
│   └── sheets_sync.py           # Google Sheets API integration
├── tests/
│   └── test_pipeline.py         # Pytest suite for idempotent ETL and KPIs
├── docker-compose.yml           # Local PostgreSQL 16 setup
├── requirements.txt             # Python dependencies
├── run_pipeline.py              # CLI entrypoint
└── vercel.json                  # Vercel routing configuration
