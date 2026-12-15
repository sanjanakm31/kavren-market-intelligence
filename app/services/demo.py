import csv
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings, project_root
from app.models import MarketObservation
from app.services.ingestion.pipeline import ingest_records


def seed_demo_data_if_empty(db: Session, *, path: Path | None = None) -> int:
    if db.scalar(select(func.count(MarketObservation.id))) > 0:
        return 0
    path = path if path is not None else Path(get_settings().demo_data_path)
    if not path.is_absolute():
        path = project_root() / path
    if not path.exists():
        raise FileNotFoundError(f"Demo data file not found: {path}")
    with path.open("r", newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    result = ingest_records(db, records, source="synthetic_demo", is_synthetic=True)
    return result["rows_inserted"]
