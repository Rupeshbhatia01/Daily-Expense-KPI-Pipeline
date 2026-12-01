import argparse
from src.config import GOOGLE_SHEET_ID, GOOGLE_SHEETS_CREDENTIALS_PATH, RAW_DATA_DIR
from src.db import get_engine, get_session_factory, init_db
from src.etl import run_etl
from src.generate_sample_data import generate_sample_csv
from src.sheets_sync import sync_to_google_sheets


def main():
    parser = argparse.ArgumentParser(description="Daily Expense & KPI Pipeline CLI")
    parser.add_argument("--init-db", action="store_true", help="Create database tables")
    parser.add_argument("--generate-sample", action="store_true", help="Generate 30 days of sample CSV data")
    parser.add_argument("--run-etl", action="store_true", help="Run CSV -> DB ETL and KPI aggregation")
    parser.add_argument("--sync-sheets", action="store_true", help="Sync KPIs to Google Sheets")
    parser.add_argument("--all", action="store_true", help="Init DB, generate sample data, and run ETL")
    args = parser.parse_args()

    engine = get_engine()
    SessionLocal = get_session_factory(engine)

    if args.init_db or args.all:
        init_db(engine)
        print("Database initialized.")

    if args.generate_sample or args.all:
        sample_path = generate_sample_csv(RAW_DATA_DIR)
        print(f"Sample CSV generated at: {sample_path}")

    if args.run_etl or args.all:
        with SessionLocal() as session:
            stats = run_etl(session, RAW_DATA_DIR)
        print(f"ETL complete: {stats}")

    if args.sync_sheets:
        with SessionLocal() as session:
            sync_stats = sync_to_google_sheets(session, GOOGLE_SHEETS_CREDENTIALS_PATH, GOOGLE_SHEET_ID)
        print(f"Google Sheets sync complete: {sync_stats}")


if __name__ == "__main__":
    main()
