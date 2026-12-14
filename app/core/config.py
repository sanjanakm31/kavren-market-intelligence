from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "KAVREN"
    database_url: str = "sqlite:///./kavren.db"
    seed_demo_data: bool = True
    demo_data_path: str = "data/demo_observations.csv"
    ingestion_token: str = ""
    max_upload_mb: int = 10
    data_gov_in_api_enabled: bool = False
    data_gov_in_api_key: str = ""
    data_gov_in_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"
    data_gov_in_base_url: str = "https://api.data.gov.in/resource"
    data_gov_in_default_limit: int = 500
    cors_origins: str = ""
    session_cookie_name: str = "kavren_session"
    session_ttl_days: int = 30
    session_cookie_secure: bool | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def secure_session_cookie(self) -> bool:
        return self.is_production if self.session_cookie_secure is None else self.session_cookie_secure


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]
