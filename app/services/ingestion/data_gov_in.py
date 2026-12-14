from typing import Any

import httpx

from app.core.config import get_settings


class DataGovInUnavailable(RuntimeError):
    pass


class DataGovInSource:
    """Optional Data.gov.in resource adapter.

    The AGMARKNET resource page may require the API to be requested/enabled for
    an account. This adapter is deliberately opt-in; CSV ingestion remains the
    supported fallback and no live data is fabricated when the API is unavailable.
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    async def fetch(self, *, state: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        cfg = self.settings
        if not cfg.data_gov_in_api_enabled or not cfg.data_gov_in_api_key:
            raise DataGovInUnavailable(
                "Data.gov.in API integration is disabled. Enable it only after the "
                "AGMARKNET resource API is available for your API key; otherwise import an official CSV export."
            )
        params: dict[str, Any] = {
            "api-key": cfg.data_gov_in_api_key,
            "format": "json",
            "limit": min(max(limit or cfg.data_gov_in_default_limit, 1), 1000),
            "offset": 0,
        }
        if state:
            params["filters[state]"] = state
        url = f"{cfg.data_gov_in_base_url.rstrip('/')}/{cfg.data_gov_in_resource_id}"
        try:
            async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": "KAVREN/1.0"}) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise DataGovInUnavailable(f"Data.gov.in request failed: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise DataGovInUnavailable(
                "The resource did not return a records array. Confirm that API access is enabled and the resource schema is current."
            )
        return payload["records"]
