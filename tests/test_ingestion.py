from sqlalchemy import select

from app.models import IngestionRun, MarketObservation
from app.services.ingestion.pipeline import ingest_records, parse_csv_bytes


def sample_row(date="2026-12-01", price="2100"):
    return {
        "date": date, "state": "Karnataka", "district": "Bengaluru Urban",
        "market": "Bengaluru", "commodity": "Tomato", "variety": "Common",
        "min_price": "1800", "max_price": "2400", "modal_price": price, "arrival_tonnes": "34.5",
    }


def test_ingestion_is_idempotent_and_updates_existing_row(client):
    _, factory = client
    with factory() as db:
        first = ingest_records(db, [sample_row()], source="test_csv")
        second = ingest_records(db, [sample_row(price="2200")], source="test_csv")
        row = db.scalar(select(MarketObservation))
        assert first["rows_inserted"] == 1
        assert second["rows_updated"] == 1
        assert row.modal_price == 2200
        assert db.scalar(select(IngestionRun).where(IngestionRun.id == first["run_id"])) is not None


def test_invalid_rows_are_audited_as_rejected(client):
    _, factory = client
    with factory() as db:
        result = ingest_records(db, [sample_row(price="not-a-number")], source="test_csv")
        assert result["rows_rejected"] == 1
        assert result["rows_inserted"] == 0
        assert result["status"] == "failed"


def test_csv_parser_supports_utf8_bom():
    rows = parse_csv_bytes("\ufeffdate,state,market,commodity,min_price,max_price,modal_price\n2026-12-01,Karnataka,Bengaluru,Tomato,100,200,150\n".encode())
    assert rows[0]["market"] == "Bengaluru"
