import csv
import io
from datetime import datetime, timezone
from itertools import islice
from typing import Iterable

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.models import IngestionRun, MarketObservation
from app.services.ingestion.normalizer import normalize_record

KEY_FIELDS = ("observation_date", "state", "district", "market", "commodity", "variety")


def _identity(row: dict):
    return tuple(row[field] for field in KEY_FIELDS)


def ingest_records(
    db: Session,
    records: Iterable[dict],
    *,
    source: str = "manual_csv",
    is_synthetic: bool = False,
    batch_size: int = 500,
) -> dict:
    """Validate and upsert input rows in bounded batches.

    The natural key makes repeated imports idempotent. Existing rows are read
    once per batch rather than issuing one SELECT per CSV row.
    """
    run = IngestionRun(source=source, status="running")
    db.add(run)
    db.flush()

    seen = inserted = updated = rejected = 0
    errors: list[str] = []
    iterator = iter(enumerate(records, start=1))

    while True:
        raw_batch = list(islice(iterator, batch_size))
        if not raw_batch:
            break
        normalized: list[tuple[int, dict]] = []
        for row_number, raw in raw_batch:
            seen += 1
            try:
                normalized.append((row_number, normalize_record(raw, source=source, is_synthetic=is_synthetic)))
            except (ValueError, TypeError) as exc:
                rejected += 1
                if len(errors) < 8:
                    errors.append(f"row {row_number}: {exc}")
        if not normalized:
            continue

        if is_synthetic:
            # The committed demo fixture is generated with a unique natural key.
            batch_objects = [MarketObservation(**row) for _, row in normalized]
            db.add_all(batch_objects)
            inserted += len(batch_objects)
            db.flush()
            continue

        identities = [_identity(row) for _, row in normalized]
        columns = tuple(getattr(MarketObservation, field) for field in KEY_FIELDS)
        existing_rows = db.scalars(select(MarketObservation).where(tuple_(*columns).in_(identities)))
        existing_by_key = {_identity({field: getattr(obj, field) for field in KEY_FIELDS}): obj for obj in existing_rows}

        for _, row in normalized:
            key = _identity(row)
            existing = existing_by_key.get(key)
            if existing is not None:
                for field, value in row.items():
                    setattr(existing, field, value)
                updated += 1
            else:
                observation = MarketObservation(**row)
                db.add(observation)
                existing_by_key[key] = observation
                inserted += 1
        db.flush()

    run.rows_seen = seen
    run.rows_inserted = inserted
    run.rows_updated = updated
    run.rows_rejected = rejected
    run.status = "completed" if rejected == 0 else ("completed_with_rejections" if inserted + updated else "failed")
    run.message = "; ".join(errors) if errors else "Ingestion completed successfully."
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "run_id": run.id,
        "status": run.status,
        "rows_seen": seen,
        "rows_inserted": inserted,
        "rows_updated": updated,
        "rows_rejected": rejected,
        "message": run.message,
    }


def parse_csv_bytes(data: bytes) -> list[dict[str, str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV must be UTF-8 encoded. Re-save it as UTF-8 and try again.") from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV is missing a header row.")
    if len(reader.fieldnames) > 80:
        raise ValueError("CSV contains too many columns.")
    return [row for row in reader if any((value or "").strip() for value in row.values())]
