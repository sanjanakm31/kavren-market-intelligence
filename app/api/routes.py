import hmac
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import IngestionRun, MarketObservation
from app.services.analytics.forecasting import forecast_market_prices
from app.services.analytics.market_analytics import (
    Dataset,
    detect_anomalies,
    get_daily_trend,
    get_market_comparison,
    get_summary,
    list_observations,
    observation_scope,
)
from app.services.ingestion.pipeline import ingest_records, parse_csv_bytes
from app.services.ingestion.data_gov_in import DataGovInSource, DataGovInUnavailable
from app.services.preview import get_preview_db

router = APIRouter(prefix="/api/v1", dependencies=[Depends(get_current_user)])


def make_read_router(get_read_db) -> APIRouter:
    read_router = APIRouter()

    @read_router.get("/meta/filters")
    def get_filters(db: Session = Depends(get_read_db)) -> dict:
        states = list(db.scalars(select(MarketObservation.state).distinct().order_by(MarketObservation.state)))
        commodities = list(db.scalars(select(MarketObservation.commodity).distinct().order_by(MarketObservation.commodity)))
        markets = list(db.scalars(select(MarketObservation.market).distinct().order_by(MarketObservation.market)))
        return {"states": states, "commodities": commodities, "markets": markets, "default_state": "Karnataka" if "Karnataka" in states else (states[0] if states else None)}


    @read_router.get("/dashboard/summary")
    def dashboard_summary(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        summary = get_summary(db, state, commodity, dataset)
        if not summary.get("has_data"):
            raise HTTPException(status_code=404, detail="No observations found for this state and commodity.")
        return summary


    @read_router.get("/analytics/daily-trend")
    def daily_trend(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        days: int = Query(90, ge=7, le=365),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        return {"state": state, "commodity": commodity, "data": get_daily_trend(db, state, commodity, days, dataset)}


    @read_router.get("/markets")
    def markets(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        result = get_market_comparison(db, state, commodity, dataset)
        return {"state": state, "commodity": commodity, "markets": result}


    @read_router.get("/observations")
    def observations(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        market: str | None = Query(None, max_length=150),
        limit: int = Query(180, ge=1, le=1000),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        rows = list_observations(db, state, commodity, market, limit, dataset)
        return {
            "state": state,
            "commodity": commodity,
            "market": market,
            "observations": [
                {
                    "date": row.observation_date.isoformat(),
                    "market": row.market,
                    "district": row.district,
                    "min_price": round(row.min_price, 2),
                    "max_price": round(row.max_price, 2),
                    "modal_price": round(row.modal_price, 2),
                    "arrival_tonnes": round(row.arrival_tonnes, 2) if row.arrival_tonnes is not None else None,
                    "is_synthetic": row.is_synthetic,
                }
                for row in reversed(rows)
            ],
        }


    @read_router.get("/analytics/anomalies")
    def anomalies(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        limit: int = Query(25, ge=1, le=100),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        return {"state": state, "commodity": commodity, "signals": detect_anomalies(db, state, commodity, limit, dataset)}


    @read_router.get("/analytics/forecast")
    def forecast(
        state: str = Query("Karnataka", min_length=2, max_length=100),
        commodity: str = Query("Tomato", min_length=2, max_length=120),
        market: str = Query("Bengaluru", min_length=2, max_length=150),
        horizon: int = Query(7, ge=1, le=14),
        district: str | None = Query(None, max_length=150),
        dataset: Dataset = Query("all"),
        db: Session = Depends(get_read_db),
    ) -> dict:
        query = select(MarketObservation).where(
            *observation_scope(state, commodity, dataset), MarketObservation.market == market
        )
        if district:
            query = query.where(MarketObservation.district == district)
        rows = list(db.scalars(query.order_by(MarketObservation.observation_date)))
        if not rows:
            raise HTTPException(status_code=404, detail="No observations found for this market and commodity.")
        districts = {row.district for row in rows}
        if len(districts) > 1:
            raise HTTPException(status_code=422, detail="This market name occurs in more than one district. Select a district.")
        result = forecast_market_prices(rows, horizon)
        return {"state": state, "commodity": commodity, "market": market, "district": rows[0].district, **result}

    return read_router


router.include_router(make_read_router(get_db))
preview_router = APIRouter(prefix="/api/v1/preview", tags=["synthetic preview"])
preview_router.include_router(make_read_router(get_preview_db))


@router.post("/ingestion/csv", status_code=status.HTTP_201_CREATED)
async def upload_csv(
    file: UploadFile = File(...),
    x_ingestion_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if settings.ingestion_token and not hmac.compare_digest(x_ingestion_token or "", settings.ingestion_token):
        raise HTTPException(status_code=401, detail="A valid X-Ingestion-Token header is required.")
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file.")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.")
    try:
        records = parse_csv_bytes(content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not records:
        raise HTTPException(status_code=422, detail="The CSV contains no data rows.")
    if len(records) > 100_000:
        raise HTTPException(status_code=413, detail="CSV contains more than 100,000 rows. Split it into smaller files.")
    result = ingest_records(db, records, source="manual_csv", is_synthetic=False)
    return {"filename": file.filename, **result}


@router.get("/ingestion/runs")
def ingestion_runs(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)) -> dict:
    runs = list(db.scalars(select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(limit)))
    return {
        "runs": [
            {
                "id": run.id,
                "source": run.source,
                "status": run.status,
                "rows_seen": run.rows_seen,
                "rows_inserted": run.rows_inserted,
                "rows_updated": run.rows_updated,
                "rows_rejected": run.rows_rejected,
                "message": run.message,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            }
            for run in runs
        ]
    }


@router.post("/ingestion/data-gov-in", status_code=status.HTTP_201_CREATED)
async def ingest_data_gov_in(
    state: str = Query("Karnataka", min_length=2, max_length=100),
    limit: int = Query(500, ge=1, le=1000),
    x_ingestion_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if settings.ingestion_token and not hmac.compare_digest(x_ingestion_token or "", settings.ingestion_token):
        raise HTTPException(status_code=401, detail="A valid X-Ingestion-Token header is required.")
    source = DataGovInSource()
    try:
        records = await source.fetch(state=state, limit=limit)
    except DataGovInUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not records:
        raise HTTPException(status_code=404, detail="The source returned no records for the selected filter.")
    return ingest_records(db, records, source="data_gov_in", is_synthetic=False)
