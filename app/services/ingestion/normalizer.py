import re
from datetime import date, datetime
from typing import Any


ALIASES = {
    "observation_date": {"date", "arrivaldate", "reporteddate", "pricedate", "observationdate"},
    "state": {"state", "statename"},
    "district": {"district", "districtname"},
    "market": {"market", "marketname", "mandi", "mandiname"},
    "commodity": {"commodity", "commodityname", "crop", "cropname"},
    "variety": {"variety", "varietyname", "grade"},
    "min_price": {"minprice", "minimumprice", "minpricersquintal", "minpriceinrsquintal"},
    "max_price": {"maxprice", "maximumprice", "maxpricersquintal", "maxpriceinrsquintal"},
    "modal_price": {"modalprice", "modalpricersquintal", "modalpriceinrsquintal", "price"},
    "arrival_tonnes": {"arrivals", "arrival", "arrivalquantity", "arrivalqty", "arrivaltonnes", "quantityarrived"},
}


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())


def _clean_text(value: Any, default: str | None = None) -> str | None:
    if value is None:
        return default
    value = str(value).strip()
    if not value or value.lower() in {"na", "n/a", "null", "none", "-", "nr"}:
        return default
    return re.sub(r"\s+", " ", value)


def _number(value: Any, field: str, optional: bool = False) -> float | None:
    if value is None or str(value).strip().lower() in {"", "na", "n/a", "null", "none", "-", "nr"}:
        if optional:
            return None
        raise ValueError(f"Missing or invalid {field}")
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError) as exc:
        if optional:
            return None
        raise ValueError(f"{field} must be numeric") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{field} must be finite")
    return number


def _parse_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("Missing observation date")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(raw[:10], fmt).date()
        except ValueError:
            continue
    # AGMARKNET exports commonly use day-first date strings.
    try:
        from dateutil.parser import parse
        return parse(raw, dayfirst=True).date()
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"Unrecognised observation date: {raw}") from exc


def normalize_record(raw: dict[str, Any], source: str = "manual_csv", is_synthetic: bool = False) -> dict[str, Any]:
    indexed = {_key(k): v for k, v in raw.items()}
    values: dict[str, Any] = {}
    for field, aliases in ALIASES.items():
        for alias in aliases:
            if alias in indexed:
                values[field] = indexed[alias]
                break

    observation_date = _parse_date(values.get("observation_date"))
    state = _clean_text(values.get("state"))
    market = _clean_text(values.get("market"))
    commodity = _clean_text(values.get("commodity"))
    if not state or not market or not commodity:
        raise ValueError("State, market and commodity are required")

    min_price = _number(values.get("min_price"), "min_price")
    max_price = _number(values.get("max_price"), "max_price")
    modal_price = _number(values.get("modal_price"), "modal_price")
    arrival_tonnes = _number(values.get("arrival_tonnes"), "arrival_tonnes", optional=True)

    if min_price is None or max_price is None or modal_price is None:
        raise ValueError("Minimum, maximum and modal prices are required")
    if min_price <= 0 or max_price <= 0 or modal_price <= 0:
        raise ValueError("Prices must be greater than zero")
    if min_price > max_price:
        raise ValueError("min_price cannot exceed max_price")
    if arrival_tonnes is not None and arrival_tonnes < 0:
        raise ValueError("arrival_tonnes cannot be negative")

    return {
        "observation_date": observation_date,
        "state": state,
        "district": _clean_text(values.get("district"), "Unknown") or "Unknown",
        "market": market,
        "commodity": commodity,
        "variety": _clean_text(values.get("variety"), "Other") or "Other",
        "min_price": min_price,
        "max_price": max_price,
        "modal_price": modal_price,
        "arrival_tonnes": arrival_tonnes,
        "source": source,
        "is_synthetic": is_synthetic,
    }
