import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.routes import preview_router, router as api_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app import models  # noqa: F401 - register ORM tables
from app.services.demo import seed_demo_data_if_empty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("kavren")
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(*, testing: bool = False) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not testing:
            Base.metadata.create_all(bind=engine)
            settings = get_settings()
            if settings.seed_demo_data:
                with SessionLocal() as db:
                    inserted = seed_demo_data_if_empty(db)
                    if inserted:
                        logger.info("Loaded %s explicitly synthetic demo observations", inserted)
        yield

    application = FastAPI(
        title="KAVREN API",
        description="Market intelligence, data quality, anomaly detection and explainable price forecasting for agricultural wholesale markets.",
        version="1.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    settings = get_settings()

    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if settings.is_production:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith("/api/v1/auth"):
            response.headers["Cache-Control"] = "no-store"
        return response

    if settings.cors_origin_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type", "X-Ingestion-Token"],
        )

    application.include_router(auth_router)
    application.include_router(api_router)
    application.include_router(preview_router)
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @application.get("/health/live", tags=["health"])
    def live():
        return {"status": "ok", "service": "kavren", "version": "1.1.0"}

    @application.get("/health/ready", tags=["health"])
    def ready():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ready", "database": "reachable"}
        except Exception as exc:  # noqa: BLE001
            logger.exception("Readiness check failed")
            from fastapi import HTTPException
            raise HTTPException(status_code=503, detail="Database is not reachable.") from exc

    return application


app = create_app()
