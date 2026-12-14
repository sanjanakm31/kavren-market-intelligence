from datetime import date

import pytest

from app.services.ingestion.normalizer import normalize_record


def test_normalizes_common_agmarknet_headers():
    row = normalize_record({
        "Arrival_Date": "14/12/2026",
        "State": "Karnataka",
        "District": "Bengaluru Urban",
        "Market": "Bengaluru",
        "Commodity": "Tomato",
        "Variety": "Common",
        "Min_Price": "1,800",
        "Max_Price": "2,400",
        "Modal_Price": "2,100",
        "Arrivals": "35.5",
    })
    assert row["observation_date"] == date(2026, 12, 14)
    assert row["modal_price"] == 2100
    assert row["arrival_tonnes"] == 35.5


def test_rejects_inverted_price_range():
    with pytest.raises(ValueError, match="min_price cannot exceed max_price"):
        normalize_record({
            "date": "2026-12-14", "state": "Karnataka", "market": "Bengaluru",
            "commodity": "Tomato", "min_price": 2500, "max_price": 1800, "modal_price": 2100,
        })


def test_rejects_missing_required_identity():
    with pytest.raises(ValueError, match="State, market and commodity are required"):
        normalize_record({"date": "2026-12-14", "min_price": 1, "max_price": 2, "modal_price": 1.5})
