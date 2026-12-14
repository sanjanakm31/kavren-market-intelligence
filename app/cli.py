import argparse
import csv
from pathlib import Path

from sqlalchemy import func, select

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import MarketObservation  # noqa: F401
from app.services.demo import seed_demo_data_if_empty
from app.services.ingestion.pipeline import ingest_records


def main() -> None:
    parser = argparse.ArgumentParser(description="KAVREN operational CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed-if-empty", help="Load synthetic demo data only when the database is empty")
    csv_parser = sub.add_parser("ingest-csv", help="Validate and ingest a source CSV")
    csv_parser.add_argument("path", type=Path)
    sub.add_parser("status", help="Print database observation counts")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if args.command == "seed-if-empty":
            count = seed_demo_data_if_empty(db)
            print(f"Inserted {count:,} synthetic demo rows. Existing records are never overwritten by demo seeding.")
        elif args.command == "ingest-csv":
            if not args.path.exists() or not args.path.is_file():
                parser.error(f"CSV file does not exist: {args.path}")
            with args.path.open("r", newline="", encoding="utf-8-sig") as handle:
                result = ingest_records(db, csv.DictReader(handle), source="cli_csv", is_synthetic=False)
            for key, value in result.items():
                print(f"{key}: {value}")
        elif args.command == "status":
            count = db.scalar(select(func.count(MarketObservation.id))) or 0
            synthetic = db.scalar(select(func.count(MarketObservation.id)).where(MarketObservation.is_synthetic.is_(True))) or 0
            print(f"observations: {count:,}\nsynthetic_demo_observations: {synthetic:,}\nsource_observations: {count-synthetic:,}")


if __name__ == "__main__":
    main()
